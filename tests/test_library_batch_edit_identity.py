"""Editing a transcript must not rewrite unrelated or damaged batch pointers."""
import json
import sqlite3

import pytest
import library

ID = 'a' * 32
OTHER = 'b' * 32
SEGMENTS = [{'start': 0.0, 'end': 1.0, 'text': 'Original κείμενο'}]


@pytest.fixture(params=['UTF-8', 'UTF-16le', 'UTF-16be'])
def database(tmp_path, monkeypatch, request):
    path = tmp_path / 'library.sqlite3'
    with sqlite3.connect(path) as conn:
        conn.execute(f"PRAGMA encoding='{request.param}'")
    monkeypatch.setattr(library, 'DB_FILE', path)
    with library._transaction() as conn:
        conn.execute('''INSERT INTO transcripts
            (id,source,title,language,method,segments,plain_text,translations,summary,
             highlights,processing_metadata,created_at,updated_at)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)''',
            (ID, 'uploaded:clip.wav', 'Original title', 'en', 'local_audio_ai',
             json.dumps(SEGMENTS, ensure_ascii=False), SEGMENTS[0]['text'],
             '{"el": []}', '{"summary":"original"}', '{}',
             '{"warnings":["Review"],"summary":{"model":"local"}}', 1, 2))
        conn.execute('''CREATE TABLE batch_queue_items (
            batch_id TEXT NOT NULL, position INTEGER NOT NULL,
            job_id TEXT NOT NULL UNIQUE, source TEXT NOT NULL, title TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'queued', error TEXT NOT NULL DEFAULT '',
            library_id TEXT NOT NULL DEFAULT '', updated_at REAL NOT NULL,
            PRIMARY KEY(batch_id, position))''')
    return path


def insert_job(path, job_id, link, position):
    with sqlite3.connect(path) as conn:
        conn.execute('INSERT INTO batch_queue_items VALUES(?,?,?,?,?,?,?,?,?)',
                     ('batch', position, job_id, 'uploaded:clip.wav', 'Journal ' + job_id,
                      'working' if link == '' else 'done', '', link, 2))


def read_rows(path):
    with sqlite3.connect(path) as conn:
        return dict((row[0], row[1:]) for row in conn.execute(
            'SELECT job_id,title,updated_at,typeof(library_id),hex(library_id),status,error,source '
            'FROM batch_queue_items ORDER BY position'))


def read_transcript(path):
    with sqlite3.connect(path) as conn:
        conn.row_factory = sqlite3.Row
        return dict(conn.execute('SELECT * FROM transcripts WHERE id=?', (ID,)).fetchone())


@pytest.mark.parametrize('own_link', [ID, '', OTHER, ID.encode('ascii'), b'\xff'])
@pytest.mark.parametrize('source_changed', [False, True])
def test_edit_isolated_by_job_identity(database, own_link, source_changed):
    insert_job(database, ID, own_link, 0)
    # The unrelated job has a damaged pointer to the transcript being edited.
    insert_job(database, OTHER, ID, 1)
    insert_job(database, 'c' * 32, 'c' * 32, 2)
    before = read_rows(database)
    saved_before = read_transcript(database)
    segments = [{'start': 0.0, 'end': 1.0, 'text': 'Edited κείμενο'}] if source_changed else SEGMENTS
    title = 'Νέος τίτλος 🙂'
    revision = library.update_revision(ID, title, segments, expected_updated_at=2)
    assert revision > 2
    saved = read_transcript(database)
    assert saved['title'] == title and saved['updated_at'] == revision
    assert json.loads(saved['segments']) == segments
    if source_changed:
        assert saved['translations'] == '{}' and saved['summary'] is None and saved['highlights'] is None
        assert json.loads(saved['processing_metadata']) == {'warnings': ['Review'], 'user_edited': True}
    else:
        assert saved == {**saved_before, 'title': title, 'updated_at': revision}
    after = read_rows(database)
    expected = dict(before)
    if own_link in (ID, ''):
        expected[ID] = (title, revision, *before[ID][2:])
    assert after == expected
    # The rejected stale edit cannot change either table.
    with pytest.raises(library.EditConflict):
        library.update_revision(ID, 'Stale', segments, expected_updated_at=2)
    assert read_rows(database) == after and read_transcript(database) == saved


def test_upload_only_edit_with_cross_job_link(database):
    insert_job(database, OTHER, ID, 0)
    before = read_rows(database)
    assert library.update_revision(ID, 'Renamed upload', SEGMENTS, expected_updated_at=2) > 2
    assert read_transcript(database)['title'] == 'Renamed upload'
    assert read_rows(database) == before


def test_edit_without_journal_table(database):
    with sqlite3.connect(database) as conn:
        conn.execute('DROP TABLE batch_queue_items')
    assert library.update_revision(ID, 'Renamed upload', SEGMENTS, expected_updated_at=2) > 2
    assert read_transcript(database)['title'] == 'Renamed upload'
