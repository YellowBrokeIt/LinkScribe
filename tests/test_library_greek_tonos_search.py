"""Modern Greek keyboard search: optional tonos, unchanged saved source."""
import json
from pathlib import Path
import sqlite3
import unicodedata

import pytest

import library
import library_backup


ID = 'a' * 32
OTHER = 'b' * 32
THIRD = 'c' * 32
FOURTH = 'd' * 32


def save(identifier, title, text, *, segments=None):
    library.save(identifier, 'uploaded:meeting.wav', title, 'el', 'local_audio_ai',
                 segments if segments is not None else [{'start': 0, 'end': 1, 'text': text}])


def snapshot():
    with library._transaction() as conn:
        return [tuple(row) for row in conn.execute('SELECT id,hex(title),hex(segments),hex(plain_text),hex(translations),hex(summary),hex(highlights),hex(processing_metadata),created_at,updated_at FROM transcripts ORDER BY id')]


def ids(query, limit=1):
    result = []
    cursor = None
    while True:
        page = library.list_page(query, limit, before=cursor)
        result.extend(row['id'] for row in page['items'])
        if page['next_cursor'] is None:
            return result
        assert len(result) <= 4
        cursor = (page['next_cursor']['created_at'], page['next_cursor']['id'])


@pytest.fixture(params=['UTF-8', 'UTF-16le', 'UTF-16be'])
def records(tmp_path, monkeypatch, request):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    with sqlite3.connect(library.DB_FILE) as conn:
        conn.execute(f"PRAGMA encoding='{request.param}'")
        conn.execute('CREATE TABLE encoding_probe (value TEXT)')
    monkeypatch.setattr(library.time, 'time', lambda: 5.0)
    save(ID, 'Συνέντευξη στην Αθήνα', 'Πότε αρχίζει; Μαΐου. café 50%')
    save(OTHER, unicodedata.normalize('NFD', 'Αθήνα'), 'Δεν έγινε ποτέ. Μαϊου. cafe 500')
    save(THIRD, 'Other', 'Μαιου café 50%')
    save(FOURTH, 'Άλλο', 'ΑΘΗΝΑ café 50%')


@pytest.mark.parametrize('query,expected', [
    ('ΑΘΗΝΑ', [FOURTH, OTHER, ID]),
    ('αθηνα', [FOURTH, OTHER, ID]),
    ('συνεντευξη', [ID]),
    ('Αθήνα', [OTHER, ID]),
    ('αθη\u0301να', [OTHER, ID]),
    ('ποτε', [OTHER, ID]),
    ('πότε', [ID]),
    ('ποτέ', [OTHER]),
    ('ΜΑΪΟΥ', [OTHER, ID]),
    ('Μαΐου', [ID]),
    ('Μαιου', [THIRD]),
    ('cafe', [OTHER]),
    ('café', [FOURTH, THIRD, ID]),
    ('cafe 50%', []),
    ('αθηνα café', [FOURTH]),
    ('αθηνα cafe', []),
    ('50%', [FOURTH, THIRD, ID]),
    ('missing', []),
])
def test_literal_paged_search(records, query, expected):
    before = snapshot()
    assert ids(query) == expected
    assert snapshot() == before


def test_real_owned_qa_transcript_search_after_backup_and_reopen(tmp_path, monkeypatch):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'source.sqlite3')
    corpus = json.loads((Path(__file__).parent / 'fixtures/summary_quality_cases.json').read_text(encoding='utf-8'))
    case = next(c for c in corpus['cases'] if c['id'] == 'summary-el-quotation-and-correction')
    save(ID, 'Πρόγραμμα συναντήσεων', '', segments=case['segments'])
    before = library.get(ID)
    assert ids('Αμαλια') == [ID]
    assert ids('ΑΙΘΟΥΣΑ Β') == [ID]
    assert ids('ΠΡΟΓΡΑΜΜΑ') == [ID]
    backup, count = library_backup.make_backup()
    assert count == 1
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'restored.sqlite3')
    assert library_backup.restore_backup(backup)['imported'] == 1
    assert library.get(ID) == before
    assert ids('Αμαλια') == [ID]
    assert ids('αιθουσα β') == [ID]


def test_damaged_cache_uses_accentless_source_search(tmp_path, monkeypatch):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    save(ID, 'Title', 'Η Αθήνα είναι όμορφη.')
    with library._transaction() as conn:
        conn.execute("UPDATE transcripts SET plain_text=CAST(X'FF' AS TEXT) WHERE id=?", (ID,))
    before = snapshot()
    assert ids('ΑΘΗΝΑ') == [ID]
    assert snapshot() == before
