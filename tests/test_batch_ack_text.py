"""Worker acknowledgement must not poison durable journal display text."""
import sqlite3

import pytest
import batch_store
import library


@pytest.fixture(params=['UTF-8', 'UTF-16le', 'UTF-16be'])
def journal(request, tmp_path, monkeypatch):
    path = tmp_path / 'journal.sqlite3'
    with sqlite3.connect(path) as conn:
        conn.execute(f"PRAGMA encoding='{request.param}'")
        conn.execute('CREATE TABLE transcripts(id TEXT PRIMARY KEY, title TEXT NOT NULL, source TEXT NOT NULL)')
    def connect():
        conn = sqlite3.connect(path)
        conn.row_factory = sqlite3.Row
        return conn
    monkeypatch.setattr(library, '_connect', connect)
    with batch_store._db() as conn:
        conn.execute("INSERT INTO batch_queue VALUES ('batch','{}','working',1,2)")
        conn.execute("INSERT INTO batch_queue_items VALUES ('batch',0,'job','source','Original','working','','',2)")
    return connect, request.param


def snapshot(connect):
    conn = connect()
    try:
        return ([tuple(row) for row in conn.execute('''SELECT status, typeof(title), hex(title),
            typeof(error), hex(error), library_id, updated_at FROM batch_queue_items''')],
            [tuple(row) for row in conn.execute('SELECT id, typeof(title), hex(title) FROM transcripts')])
    finally:
        conn.close()


@pytest.mark.parametrize('field', ['title', 'error'])
@pytest.mark.parametrize('value', [b'bytes', 12, None, '\ud800'])
def test_invalid_worker_text_is_atomic(journal, field, value):
    connect, _ = journal
    before = snapshot(connect)
    with pytest.raises(ValueError, match=batch_store.UNREADABLE_ITEM_METADATA):
        batch_store.mark_item('job', 'error', **{field: value})
    assert snapshot(connect) == before


def test_saved_blob_title_is_not_copied(journal):
    connect, encoding = journal
    with batch_store._db() as conn:
        conn.execute('INSERT INTO transcripts(id,title,source) VALUES (?,?,?)', ('job', 'Greek Ελληνικά'.encode(encoding), 'source'))
    before = snapshot(connect)
    with pytest.raises(ValueError, match=batch_store.UNREADABLE_ITEM_METADATA):
        batch_store.mark_item('job', 'done', library_id='job')
    assert snapshot(connect) == before


def test_malformed_saved_text_is_not_copied(journal):
    connect, encoding = journal
    if encoding != 'UTF-8':
        pytest.skip('malformed UTF-8 TEXT fixture')
    with batch_store._db() as conn:
        conn.execute("INSERT INTO transcripts(id,title,source) VALUES ('job', CAST(X'FF' AS TEXT), 'source')")
    before = snapshot(connect)
    with pytest.raises(ValueError, match=batch_store.UNREADABLE_ITEM_METADATA):
        batch_store.mark_item('job', 'done', library_id='job')
    assert snapshot(connect) == before


def test_valid_unicode_and_removal(journal):
    connect, _ = journal
    with batch_store._db() as conn:
        conn.execute('INSERT INTO transcripts(id,title,source) VALUES (?,?,?)', ('job', 'Ελληνικά 🙂', 'source'))
    assert batch_store.mark_item('job', 'done', title='Old', library_id='job') == 'done'
    with batch_store._db() as conn:
        row = conn.execute('SELECT title,library_id FROM batch_queue_items').fetchone()
        assert tuple(row) == ('Ελληνικά 🙂', 'job')
        conn.execute("DELETE FROM transcripts WHERE id='job'")
    assert batch_store.mark_item('job', 'done', library_id='job') == 'error'
    with batch_store._db() as conn:
        row = conn.execute('SELECT title,error,library_id FROM batch_queue_items').fetchone()
        assert tuple(row) == ('Ελληνικά 🙂', batch_store.REMOVED_ERROR, '')
