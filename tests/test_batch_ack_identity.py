"""Worker acknowledgement cannot create a cross-job library link."""
import sqlite3

import pytest
import batch_store
import library


@pytest.fixture(params=['UTF-8', 'UTF-16le', 'UTF-16be'])
def journal(request, tmp_path, monkeypatch):
    path = tmp_path / 'journal.sqlite3'
    with sqlite3.connect(path) as conn:
        conn.execute(f"PRAGMA encoding='{request.param}'")
        conn.executescript('''CREATE TABLE transcripts(id TEXT PRIMARY KEY, title TEXT NOT NULL, source TEXT NOT NULL);
            INSERT INTO transcripts(id,title,source) VALUES ('other','Unrelated transcript','other source');''')
    def connect():
        conn = sqlite3.connect(path)
        conn.row_factory = sqlite3.Row
        return conn
    monkeypatch.setattr(library, '_connect', connect)
    with batch_store._db() as conn:
        conn.execute("INSERT INTO batch_queue VALUES ('batch','{}','working',1,2)")
        conn.execute("INSERT INTO batch_queue_items VALUES ('batch',0,'job','source','Original','working','','',2)")
    return connect


def snapshot(connect):
    conn = connect()
    try:
        return ([tuple(row) for row in conn.execute('SELECT * FROM batch_queue_items')],
                [tuple(row) for row in conn.execute('SELECT * FROM transcripts ORDER BY id')])
    finally:
        conn.close()


@pytest.mark.parametrize('status,link', [('done','other'), ('working','other'), ('error','other'),
    ('queued','other'), ('done','missing'), ('done',''), ('working',b'job'), ('error',None)])
def test_invalid_acknowledgement_is_atomic(journal, status, link):
    before = snapshot(journal)
    with pytest.raises(ValueError, match=batch_store.UNREADABLE_LIBRARY_LINK):
        batch_store.mark_item('job', status, title='Replacement', library_id=link)
    assert snapshot(journal) == before


def test_valid_ack_preserves_edited_title(journal):
    conn = journal()
    try:
        with conn:
            conn.execute("INSERT INTO transcripts(id,title,source) VALUES ('job','Επεξεργασμένο 🙂','source')")
    finally:
        conn.close()
    assert batch_store.mark_item('job', 'done', title='Stale', library_id='job') == 'done'
    item = snapshot(journal)[0][0]
    assert (item[4], item[5], item[7]) == ('Επεξεργασμένο 🙂', 'done', 'job')


def test_missing_own_transcript_preserves_removal(journal):
    assert batch_store.mark_item('job', 'done', library_id='job') == 'error'
    item = snapshot(journal)[0][0]
    assert (item[4], item[5], item[6], item[7]) == ('Original', 'error', batch_store.REMOVED_ERROR, '')
    assert batch_store.mark_item('job', 'error', error='Late failure') == 'error'
    assert snapshot(journal)[0][0][6] == batch_store.REMOVED_ERROR


def test_valid_pending_links_unchanged(journal):
    assert batch_store.mark_item('job', 'working', library_id='job') == 'working'
    assert batch_store.mark_item('job', 'queued') == 'queued'
    assert snapshot(journal)[0][0][7] == ''
