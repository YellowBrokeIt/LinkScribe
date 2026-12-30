"""Batch warning projection must preserve saturated provenance and source text."""
import json
import sqlite3

import pytest
import library

NOTE = library._SOURCE_SUBTITLE_NUL_WARNING
SOURCE = [{'start': 0., 'end': 2., 'text': 'Hello κόσμε', 'speaker': 'Αλίκη'}]


@pytest.mark.parametrize('encoding', ['UTF-8', 'UTF-16le', 'UTF-16be'])
@pytest.mark.parametrize('field', ['text', 'speaker'])
def test_saturated_edit_visible_in_batch(tmp_path, monkeypatch, encoding, field):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    with sqlite3.connect(library.DB_FILE) as db:
        db.execute(f"PRAGMA encoding='{encoding}'")
        db.execute('CREATE TABLE encoding_probe(value TEXT)')
    history = [f'Existing warning {i}' for i in range(100)]
    library.save('a', 'source', 'Clip', 'el', 'saved', SOURCE, processing_metadata={'warnings': history})
    damaged = [{**SOURCE[0], field: SOURCE[0][field] + '\x00'}]
    library.update_revision('a', 'Edited', damaged)
    with sqlite3.connect(library.DB_FILE) as db:
        before = db.execute('SELECT * FROM transcripts').fetchall()
    assert library.get('a')['processing_metadata']['warnings'] == history + [NOTE]
    assert library.get_processing_warnings(['a', 'missing', 'a']) == {'a': history + [NOTE]}
    with sqlite3.connect(library.DB_FILE) as db:
        assert db.execute('SELECT * FROM transcripts').fetchall() == before
    library.update_revision('a', 'Fixed', SOURCE)
    assert library.get_processing_warnings(['a']) == {'a': history}


def test_literal_escape_and_already_stored_note(tmp_path, monkeypatch):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    library.save('a', 'source', 'Clip', 'el', 'saved', SOURCE)
    library.update_revision('a', 'Edited', [{**SOURCE[0], 'text': r'Literal \u0000 sequence'}])
    library.save('b', 'source', 'Clip', 'el', 'saved', SOURCE)
    library.update_revision('b', 'Edited', [{**SOURCE[0], 'text': 'Actual\x00 NUL'}])
    assert library.get_processing_warnings(['a', 'b']) == {'a': [], 'b': [NOTE]}


def test_only_candidate_segments_are_decoded(tmp_path, monkeypatch):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    for key in ('clean', 'edited', 'damaged', 'stored'):
        library.save(key, 'source', 'Clip', 'el', 'saved', SOURCE,
                     processing_metadata={'warnings': [str(i) for i in range(100)]} if key == 'damaged' else {})
    library.update_revision('edited', 'Edited', [{**SOURCE[0], 'text': 'Clean edit'}])
    for key in ('damaged', 'stored'):
        library.update_revision(key, 'Edited', [{**SOURCE[0], 'text': 'Actual\x00 NUL'}])
    decode = library._decode_source_segments
    calls = []
    def observed(raw):
        calls.append(raw)
        return decode(raw)
    monkeypatch.setattr(library, '_decode_source_segments', observed)
    result = library.get_processing_warnings(['clean', 'edited', 'damaged', 'stored'])
    assert result['damaged'][-1] == NOTE
    assert result['stored'] == [NOTE]
    assert result['clean'] == result['edited'] == []
    # Recheck both candidate rows, including one with a stored notice that
    # could now be obsolete. Clean source rows must still not be decoded.
    assert len(calls) == 2
    assert all('Actual\x00 NUL' == json.loads(raw)[0]['text'] for raw in calls)


@pytest.mark.parametrize('encoding', ['utf-8', 'utf-16'])
def test_legacy_blob_and_damaged_candidate(tmp_path, monkeypatch, encoding):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    for key in ('a', 'b'):
        library.save(key, 'source', 'Clip', 'el', 'saved', SOURCE,
                     processing_metadata={'user_edited': True})
    raw = json.dumps([{**SOURCE[0], 'speaker': 'Αλίκη\x00'}], ensure_ascii=False).encode(encoding)
    with sqlite3.connect(library.DB_FILE) as db:
        db.execute('UPDATE transcripts SET segments=? WHERE id=?', (raw, 'a'))
        db.execute('UPDATE transcripts SET segments=? WHERE id=?', (b'not valid JSON', 'b'))
    assert library.get_processing_warnings(['a', 'b']) == {'a': [NOTE], 'b': []}
