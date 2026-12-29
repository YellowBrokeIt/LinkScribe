"""A saved source must have native text storage before binding it to a batch."""
import io
import json
import sqlite3
import zipfile

import pytest
from fastapi.testclient import TestClient

import app
import batch_store
import library

BID = 'a' * 32
IDS = ['1' * 32, '2' * 32]
SOURCES = ['https://vimeo.com/12345671', 'https://vimeo.com/12345672']
NOTICE = 'Saved transcript data could not be read; the library record was not changed.'
SEG = {'start': 0.0, 'end': 1.0, 'text': 'Καλημέρα from the correct source.'}


def raw_rows():
    with library._transaction() as db:
        return (list(map(tuple, db.execute('SELECT id,typeof(source),hex(source),title FROM transcripts ORDER BY id'))),
                list(map(tuple, db.execute('SELECT * FROM batch_queue_items ORDER BY job_id'))))


@pytest.mark.parametrize('encoding', ['UTF-8', 'UTF-16le', 'UTF-16be'])
@pytest.mark.parametrize('source_storage', ['equal-blob', 'other-blob', 'healthy', 'different-text'])
@pytest.mark.parametrize('state', ['done', 'working', 'queued'])
def test_saved_source_storage_projection(monkeypatch, tmp_path, encoding, source_storage, state):
    db_path = tmp_path / 'journal.sqlite3'
    with sqlite3.connect(db_path) as db:
        db.execute(f"PRAGMA encoding='{encoding}'")
        db.execute('CREATE TABLE encoding_probe(value TEXT)')
    monkeypatch.setattr(library, 'DB_FILE', db_path)
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    batch_store.create(BID, [dict(id=i, source=s, title='Saved') for i, s in zip(IDS, SOURCES)], {})
    for i, s in zip(IDS, SOURCES):
        library.save(i, s, 'Saved', 'el', 'local_audio_ai', [SEG])
    if state != 'queued':
        batch_store.mark_item(IDS[0], state, library_id=IDS[0] if state == 'done' else '')
    batch_store.mark_item(IDS[1], 'done', library_id=IDS[1])
    batch_store.mark_batch(BID, 'done' if state == 'done' else 'error')
    if source_storage != 'healthy':
        value = {'equal-blob': SOURCES[0].encode(encoding),
                 'other-blob': SOURCES[1].encode(encoding),
                 'different-text': SOURCES[1]}[source_storage]
        with library._transaction() as db:
            db.execute('UPDATE transcripts SET source=? WHERE id=?', (value, IDS[0]))
    before = raw_rows()
    stored = batch_store.get(BID)
    expected_error = (NOTICE if source_storage.endswith('blob') else
                      batch_store.SOURCE_MISMATCH_ERROR if source_storage == 'different-text' else '')
    first, second = stored['jobs']
    assert (first['status'], first['error'], first['library_id']) == (
        ('error', expected_error, '') if expected_error else
        (state, '', IDS[0] if state == 'done' else ''))
    assert second['status'] == 'done' and second['library_id'] == IDS[1]
    assert batch_store.recent() == [stored]
    with batch_store.archive_snapshot(BID) as (snapshot, get_record):
        assert snapshot == stored
        assert get_record(IDS[1])['segments'] == [SEG]
    # The HTTP status/history and a real ZIP export must agree with the
    # durable projection. TestClient does not launch a new worker pool.
    client = TestClient(app.app)
    detail = client.get(f'/api/batches/{BID}')
    assert detail.status_code == 200, detail.text
    assert detail.json()['jobs'][0]['status'] == first['status']
    assert detail.json()['jobs'][0]['library_id'] == first['library_id']
    history = client.get('/api/batches').json()['items'][0]
    assert history['failed'] == int(bool(expected_error))
    response = client.get(f'/api/batches/{BID}/download')
    assert response.status_code == 200, response.text
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        assert archive.testzip() is None
        report = json.loads(archive.read('batch-report.json'))
        assert report['failed'] == int(bool(expected_error))
        if expected_error:
            assert report['items'][0]['error'] == expected_error
            assert not report['items'][0]['library_id']
            assert not any(n.startswith('01_') for n in archive.namelist())
        else:
            assert any(n.startswith('01_') for n in archive.namelist())
        second_json = next(n for n in archive.namelist() if n.startswith('02_') and n.endswith('/transcript.json'))
        assert json.loads(archive.read(second_json))['segments'] == [SEG]
    assert raw_rows() == before
