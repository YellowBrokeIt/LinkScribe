"""A confirmed deletion must remove the record and durably close its batch item."""
import sqlite3

import pytest
from fastapi.testclient import TestClient

import app
import batch_store
import library

ID = 'a' * 32
OTHER = 'b' * 32
BATCH = 'c' * 32
SOURCE = 'https://vimeo.com/12345671'
SEGMENTS = [{'start': 0, 'end': 1, 'text': 'Καλημέρα.'}]


@pytest.fixture
def site(tmp_path, monkeypatch):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    app.jobs.clear()
    app.batches.clear()
    with TestClient(app.app, raise_server_exceptions=False) as client:
        batch_store.create(BATCH, [{'id': ID, 'source': SOURCE, 'title': 'First'},
                                   {'id': OTHER, 'source': SOURCE, 'title': 'Other'}], {})
        for identifier in (ID, OTHER):
            library.save(identifier, SOURCE, 'Saved', 'el', 'local_audio_ai', SEGMENTS)
            batch_store.mark_item(identifier, 'done', library_id=identifier)
        folder = app.DATA_DIR / ID
        folder.mkdir(parents=True)
        (folder / 'transcript.txt').write_text('keep on failed deletion')
        yield client, folder
    app.jobs.clear()
    app.batches.clear()


def sql(statement):
    with sqlite3.connect(library.DB_FILE) as conn:
        conn.executescript(statement)


def snapshot():
    with sqlite3.connect(library.DB_FILE) as conn:
        return tuple(conn.execute(f'SELECT * FROM {table} ORDER BY 1,2').fetchall()
                     for table in ('transcripts', 'batch_queue', 'batch_queue_items'))


@pytest.mark.parametrize('trigger', [
    f"CREATE TRIGGER t BEFORE UPDATE ON batch_queue_items WHEN OLD.job_id='{ID}' BEGIN SELECT RAISE(IGNORE); END;",
    f"CREATE TRIGGER t BEFORE DELETE ON transcripts WHEN OLD.id='{ID}' BEGIN SELECT RAISE(IGNORE); END;",
    f"CREATE TRIGGER t AFTER UPDATE ON batch_queue_items WHEN OLD.job_id='{ID}' BEGIN UPDATE batch_queue_items SET title='Wrong' WHERE job_id='{OTHER}'; END;",
    f"CREATE TRIGGER t AFTER DELETE ON transcripts WHEN OLD.id='{ID}' BEGIN UPDATE batch_queue_items SET status='done' WHERE job_id='{ID}'; END;",
    f"CREATE TRIGGER t AFTER DELETE ON transcripts WHEN OLD.id='{ID}' BEGIN DELETE FROM transcripts WHERE id='{OTHER}'; END;",
])
def test_failed_deletion_rolls_back_both_records_and_files(site, trigger):
    client, folder = site
    sql(trigger)
    before = snapshot()
    response = client.delete('/api/library/' + ID)
    assert snapshot() == before
    assert (folder / 'transcript.txt').exists()
    assert response.status_code == 409, response.text
    assert 'not changed' in response.json()['detail']


def test_success_and_unrelated_audit_trigger(site):
    client, folder = site
    sql('CREATE TABLE audit (id TEXT); CREATE TRIGGER t AFTER DELETE ON transcripts BEGIN INSERT INTO audit VALUES(OLD.id); END;')
    response = client.delete('/api/library/' + ID)
    assert response.status_code == 200 and response.json()['ok']
    assert library.get(ID) is None and library.get(OTHER) is not None
    item = batch_store.get(BATCH)['jobs'][0]
    assert (item['status'], item['error'], item['library_id']) == ('error', batch_store.REMOVED_ERROR, '')
    assert not folder.exists()
    with sqlite3.connect(library.DB_FILE) as conn:
        assert conn.execute('SELECT id FROM audit').fetchall() == [(ID,)]
    assert client.delete('/api/library/' + ID).status_code == 404


def test_existing_terminal_receipt_unchanged_on_second_removal(site):
    client, _ = site
    assert client.delete('/api/library/' + ID).status_code == 200
    before = batch_store.get(BATCH)['jobs'][0]
    library.save(ID, SOURCE, 'Restored', 'el', 'local_audio_ai', SEGMENTS)
    assert client.delete('/api/library/' + ID).status_code == 200
    assert batch_store.get(BATCH)['jobs'][0] == before
