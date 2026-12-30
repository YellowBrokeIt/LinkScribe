"""Search ordinary phrases spanning ASR segment boundaries without rewriting text."""
import json
import sqlite3

import pytest

import library


ID = 'a' * 32
OTHER = 'b' * 32
SOURCE = [
    {'start': 0, 'end': 1, 'text': 'Original source'},
    {'start': 1, 'end': 2, 'text': 'phrase about 50%'},
]
EL = [dict(SOURCE[0], text='Η Αθήνα', speaker='Hidden label'),
      dict(SOURCE[1], text='σήμερα είναι όμορφη.')]
EN = [dict(SOURCE[0], text='Separate English'),
      dict(SOURCE[1], text='rendering.')]


def ids(query):
    return [row['id'] for row in library.list_items(query)]


def snapshot():
    with library._transaction() as db:
        return [tuple(row) for row in db.execute('SELECT * FROM transcripts ORDER BY id')]


@pytest.fixture(params=['UTF-8', 'UTF-16le', 'UTF-16be'])
def records(tmp_path, monkeypatch, request):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    with sqlite3.connect(library.DB_FILE) as db:
        db.execute(f"PRAGMA encoding='{request.param}'")
        db.execute('CREATE TABLE encoding_probe (value TEXT)')
    with library._transaction() as db:
        for identifier, title, translations in ((ID, 'Title\nline', {'el': EL, 'en': EN}),
                                                (OTHER, 'Other', {})):
            db.execute('''INSERT INTO transcripts
                (id,source,title,language,method,segments,plain_text,translations,created_at,updated_at)
                VALUES (?,?,?,?,?,?,?,?,?,?)''',
                (identifier, 'uploaded:meeting.wav', title, 'en', 'saved',
                 json.dumps(SOURCE), library._plain(SOURCE), json.dumps(translations), 5, 5))


def test_ordinary_phrase_across_source_segments_and_pages(records):
    before = snapshot()
    page = library.list_page('source phrase', 1)
    assert [row['id'] for row in page['items']] == [OTHER]
    cursor = page['next_cursor']
    assert cursor
    following = library.list_page('source phrase', 1, before=(cursor['created_at'], cursor['id']))
    assert [row['id'] for row in following['items']] == [ID]
    assert following['next_cursor'] is None
    assert following['items'][0]['preview'] == 'Original source\nphrase about 50%'
    assert snapshot() == before


@pytest.mark.parametrize('query', ['English rendering', 'ΑΘΗΝΑ ΣΗΜΕΡΑ', 'Αθήνα σήμερα', 'Αθη\u0301να ση\u0301μερα'])
def test_phrase_across_saved_translation_segments(records, query):
    before = snapshot()
    assert ids(query) == [ID]
    assert snapshot() == before


def test_original_literal_matches_and_no_unrelated_matches(records):
    for query in ('source\nphrase', '50%', 'Original source'):
        assert ids(query) == [OTHER, ID]
    assert ids('Title\nline') == [ID]
    assert ids('Title line') == [ID]  # ordinary phrases match title whitespace
    for query in ('sourcephrase', '50X', 'Titleline', 'Hidden label',
                  'όμορφη. Separate', 'Αθηνά σήμερα', 'English renderingX'):
        assert ids(query) == []


def test_phrase_in_recovered_source_cache(records):
    with library._transaction() as db:
        db.execute("UPDATE transcripts SET plain_text=X'FF' WHERE id=?", (ID,))
    assert ids('source phrase') == [OTHER, ID]
    with library._transaction() as db:
        assert db.execute('SELECT hex(plain_text) FROM transcripts WHERE id=?', (ID,)).fetchone()[0] == 'FF'


def test_phrase_in_healthy_target_of_damaged_translation(records):
    invalid = {'el': [dict(EL[0], end=3), EL[1]], 'en': EN}
    with library._transaction() as db:
        db.execute('UPDATE transcripts SET translations=? WHERE id=?', (json.dumps(invalid), ID))
    before = snapshot()
    assert ids('English rendering') == [ID]
    assert ids('ΑΘΗΝΑ ΣΗΜΕΡΑ') == []
    assert snapshot() == before
