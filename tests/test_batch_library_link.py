"""Damaged journal pointers cannot hide history or open another transcript."""
import json
import sqlite3

import pytest
import batch_store

NOTICE = "Saved batch item library link could not be read; stored item data was not changed."


@pytest.fixture(params=['UTF-8', 'UTF-16le', 'UTF-16be'])
def journal(request):
    conn = sqlite3.connect(':memory:')
    conn.row_factory = sqlite3.Row
    conn.execute(f"PRAGMA encoding='{request.param}'")
    conn.executescript('''CREATE TABLE transcripts(id TEXT PRIMARY KEY, source TEXT NOT NULL);
        CREATE TABLE batch_queue(id TEXT, options TEXT, status TEXT, created_at REAL, updated_at REAL);
        CREATE TABLE batch_queue_items(batch_id TEXT, position INTEGER, job_id TEXT, source TEXT,
        title TEXT, status TEXT, error TEXT, library_id TEXT, updated_at REAL);
        INSERT INTO batch_queue VALUES ('batch','{}','done',1,2);
        INSERT INTO batch_queue_items VALUES ('batch',0,'first','https://vimeo.com/12345671','Ελληνικά 🙂','done','','first',2);
        INSERT INTO batch_queue_items VALUES ('batch',1,'second','https://vimeo.com/12345672','Other','done','','second',2);
        INSERT INTO batch_queue_items VALUES ('batch',2,'pending','https://vimeo.com/12345673','Pending','queued','','',2);''')
    try:
        yield conn
    finally:
        conn.close()


def read(conn):
    batch = conn.execute(f'SELECT {batch_store._BATCH_COLUMNS} FROM batch_queue').fetchone()
    return batch_store._read_batch(conn, batch)


def raw(conn):
    return [tuple(row) for row in conn.execute('SELECT job_id, typeof(library_id), hex(library_id), status FROM batch_queue_items ORDER BY position')]


@pytest.mark.parametrize('bad', ['second', b'first', b'\xff'])
def test_invalid_link_is_local_and_non_destructive(journal, bad):
    original = read(journal)
    journal.execute('UPDATE batch_queue_items SET library_id=? WHERE job_id=?', (bad, 'first'))
    before = raw(journal)
    view = read(journal)
    assert view['jobs'][0]['library_id'] == ''
    assert view['jobs'][0]['journal_warning'] == NOTICE
    assert view['jobs'][0]['status'] == 'done'
    assert view['jobs'][1:] == original['jobs'][1:]
    json.dumps(view, ensure_ascii=False, allow_nan=False).encode('utf-8')
    assert raw(journal) == before
    with pytest.raises(ValueError, match=NOTICE):
        batch_store._admit_item_write(journal, 'first')
    assert batch_store._admit_item_write(journal, 'second')['status'] == 'done'
    assert batch_store._admit_item_write(journal, 'pending')['status'] == 'queued'
    assert raw(journal) == before


def test_native_valid_links_unchanged(journal):
    view = read(journal)
    assert [item['library_id'] for item in view['jobs']] == ['first', 'second', '']
    assert all('journal_warning' not in item for item in view['jobs'])
    for item in view['jobs']:
        assert batch_store._admit_item_write(journal, item['id'])['status'] == item['status']


def test_invalid_utf8_text_link_is_not_decoded():
    conn = sqlite3.connect(':memory:')
    conn.row_factory = sqlite3.Row
    try:
        conn.executescript('''CREATE TABLE transcripts(id TEXT PRIMARY KEY, source TEXT NOT NULL);
        CREATE TABLE batch_queue(id TEXT, options TEXT, status TEXT, created_at REAL, updated_at REAL);
            CREATE TABLE batch_queue_items(batch_id TEXT, position INTEGER, job_id TEXT, source TEXT,
            title TEXT, status TEXT, error TEXT, library_id TEXT, updated_at REAL);
            INSERT INTO batch_queue VALUES ('batch','{}','done',1,2);
            INSERT INTO batch_queue_items VALUES ('batch',0,'first','source','title','done','',CAST(X'FF' AS TEXT),2);''')
        before = raw(conn)
        item = read(conn)['jobs'][0]
        assert item['library_id'] == '' and item['journal_warning'] == NOTICE
        with pytest.raises(ValueError, match=NOTICE):
            batch_store._admit_item_write(conn, 'first')
        assert raw(conn) == before
    finally:
        conn.close()


@pytest.mark.parametrize('bad', ['second', b'first', b'\xff'])
def test_invalid_link_blocks_write_admission_independently(journal, bad):
    journal.execute('UPDATE batch_queue_items SET library_id=? WHERE job_id=?', (bad, 'first'))
    before = raw(journal)
    with pytest.raises(ValueError, match=NOTICE):
        batch_store._admit_item_write(journal, 'first')
    assert raw(journal) == before
