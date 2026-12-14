"""Damaged journal timestamps must not block intact batch history or exports."""
import io
import json
import sqlite3
import zipfile

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import app
import batch_store
import library

BAD, GOOD, OLDER = 'a' * 32, 'b' * 32, 'c' * 32
IDS = ['1' * 32, '2' * 32, '3' * 32]
NOTICE = 'Saved batch timestamps could not be read; stored batch data was not changed.'
OPTIONS = dict(mode='audio', language='el', model='small', speakers=False,
               target='none', summary=False, highlights=False)
SEGMENTS = [{'start': 0, 'end': 1, 'text': 'Πραγματικό κείμενο'}]


def seed(tmp_path, monkeypatch, encoding, terminal):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    with sqlite3.connect(library.DB_FILE) as conn:
        conn.execute(f"PRAGMA encoding='{encoding}'")
        conn.execute('CREATE TABLE encoding_probe (value TEXT)')
    for batch_id, job_id, timestamp in zip((BAD, GOOD, OLDER), IDS, (2, 3, 1)):
        item = {'id': job_id, 'source': 'https://vimeo.com/12345678', 'title': 'Ελληνικά'}
        batch_store.create(batch_id, [item], OPTIONS)
        if terminal:
            library.save(job_id, item['source'], item['title'], 'el', 'local_audio_ai', SEGMENTS)
            batch_store.mark_item(job_id, 'done', library_id=job_id)
            batch_store.mark_batch(batch_id, 'done')
        with library._transaction() as conn:
            conn.execute('UPDATE batch_queue SET created_at=?,updated_at=? WHERE id=?',
                         (timestamp, timestamp, batch_id))


def snapshot():
    with library._transaction() as conn:
        return [tuple(row) for row in conn.execute('''SELECT id,status,hex(created_at),typeof(created_at),
            hex(updated_at),typeof(updated_at),options FROM batch_queue ORDER BY id''')]


@pytest.mark.parametrize('encoding,invalid_hex', [('UTF-8', 'FF'), ('UTF-16le', '00D8'), ('UTF-16be', 'D800')])
@pytest.mark.parametrize('field', ['created_at', 'updated_at'])
@pytest.mark.parametrize('damage', ['text', 'blob', 'infinity', 'negative', 'nonnumeric'])
def test_invalid_timestamp_history_and_archive(tmp_path, monkeypatch, encoding, invalid_hex, field, damage):
    seed(tmp_path, monkeypatch, encoding, terminal=True)
    with library._transaction() as conn:
        if damage == 'text':
            conn.execute(f"UPDATE batch_queue SET {field}=CAST(X'{invalid_hex}' AS TEXT) WHERE id=?", (BAD,))
        else:
            value = {'blob': b'123', 'infinity': float('inf'), 'negative': -1, 'nonnumeric': 'bad'}[damage]
            conn.execute(f'UPDATE batch_queue SET {field}=? WHERE id=?', (value, BAD))
    before = snapshot()
    saved = batch_store.get(BAD)
    assert saved[field] is None
    assert saved['status'] == 'done' and saved['timestamp_warning'] == NOTICE
    assert saved['jobs'][0]['library_id'] == IDS[0]
    assert [b['id'] for b in batch_store.recent()] == ([GOOD, OLDER, BAD] if field == 'created_at' else [GOOD, BAD, OLDER])
    assert 'timestamp_warning' not in batch_store.get(GOOD)
    json.dumps(batch_store.recent(), allow_nan=False, ensure_ascii=False).encode('utf-8')
    site = FastAPI()
    site.get('/api/batches')(app.list_saved_batches)
    site.get('/api/batches/{batch_id}')(app.batch_status)
    site.get('/api/batches/{batch_id}/download')(app.batch_download)
    with TestClient(site, raise_server_exceptions=False) as client:
        history = client.get('/api/batches')
        assert history.status_code == 200
        assert len(history.json()['items']) == 3
        assert next(row for row in history.json()['items'] if row['id'] == BAD)['timestamp_warning'] == NOTICE
        detail = client.get(f'/api/batches/{BAD}')
        assert detail.status_code == 200 and detail.json()['status'] == 'done'
        assert NOTICE in detail.json()['stage']
        download = client.get(f'/api/batches/{BAD}/download')
        assert download.status_code == 200
    with zipfile.ZipFile(io.BytesIO(download.content)) as archive:
        assert archive.testzip() is None
        report = json.loads(archive.read('batch-report.json'))
        assert report['batch_timestamp_warning'] == NOTICE
        assert report['failed'] == 0 and report['completed'] == 1
        assert archive.read('01_11111111/transcript.txt').decode() == SEGMENTS[0]['text'] + '\n'
    assert snapshot() == before


def test_pending_recovery_keeps_valid_order_and_all_eligible_batches(tmp_path, monkeypatch):
    seed(tmp_path, monkeypatch, 'UTF-8', terminal=False)
    with library._transaction() as conn:
        conn.execute("UPDATE batch_queue SET created_at=CAST(X'FF' AS TEXT) WHERE id=?", (BAD,))
    before = snapshot()
    assert [b['id'] for b in batch_store.unfinished()] == [OLDER, GOOD, BAD]
    submitted = []
    monkeypatch.setattr(app.pool, 'submit', lambda fn, batch_id, *args: submitted.append(batch_id))
    app._restore_pending_batches()
    assert submitted == [OLDER, GOOD, BAD]
    assert set(app.jobs) == set(IDS)
    assert snapshot() == before
