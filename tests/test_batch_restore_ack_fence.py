"""A library-only restore cannot cancel a batch's durable deletion receipt."""
import io
import json
import zipfile

import pytest
from fastapi.testclient import TestClient

import app
import batch_store
import library
import library_backup


SOURCES = ['https://vimeo.com/12345671', 'https://vimeo.com/12345672']


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    app.jobs.clear()
    app.batches.clear()
    yield
    app.jobs.clear()
    app.batches.clear()


@pytest.mark.parametrize('status', ['done', 'error', 'queued', 'working'])
def test_deleted_job_receipt_survives_restore_and_late_ack(isolated, status):
    bid, jid = '1' * 32, '2' * 32
    segments = [{'start': 0, 'end': 1, 'text': 'Καλημέρα. Good morning.'}]
    batch_store.create(bid, [{'id': jid, 'source': SOURCES[0], 'title': 'Original'}], {})
    batch_store.claim_item(jid)
    library.save(jid, SOURCES[0], 'Original', 'el', 'local_audio_ai', segments)
    backup, count = library_backup.make_backup()
    assert count == 1 and batch_store.delete_library_record(jid)
    receipt = batch_store.get(bid)
    assert receipt['jobs'][0]['error'] == batch_store.REMOVED_ERROR
    assert library_backup.restore_backup(backup)['imported'] == 1
    saved = library.get(jid)
    assert saved['segments'] == segments
    assert batch_store.mark_item(jid, status, title='Stale worker', error='Late error',
                                 library_id=jid if status == 'done' else '') == 'error'
    assert batch_store.get(bid) == receipt
    assert library.get(jid) == saved
    assert batch_store.claim_item(jid) == {'status': 'error', 'error': batch_store.REMOVED_ERROR}


def test_actual_api_restore_between_worker_argument_capture_and_ack(isolated, monkeypatch):
    work = []
    monkeypatch.setattr(app.pool, 'submit', lambda fn, *args: work.append((fn, args)))
    with TestClient(app.app) as client:
        response = client.post('/api/batch', data={'urls': '\n'.join(SOURCES),
                               'consent': 'true', 'mode': 'audio'})
        assert response.status_code == 200
        bid = response.json()['id']
        first, second = [j['id'] for j in batch_store.get(bid)['jobs']]
        segments = [{'start': 0, 'end': 1, 'text': 'Καλημέρα. Good morning.'}]
        monkeypatch.setattr(app, '_process_link', lambda jid, *_: app._write_exports(
            jid, segments, 'el', 'local_audio_ai'))
        original_mark = batch_store.mark_item
        observed = []

        def interleave(jid, status, **kwargs):
            if jid == first and status == 'done':
                backup = client.get('/api/library/backup')
                assert backup.status_code == 200
                assert client.delete(f'/api/library/{first}').status_code == 200
                restored = client.post('/api/library/restore', files={
                    'file': ('backup.zip', backup.content, 'application/zip')})
                assert restored.status_code == 200 and restored.json()['imported'] == 1
                observed.append(batch_store.get(bid)['jobs'][0]['error'])
            return original_mark(jid, status, **kwargs)

        monkeypatch.setattr(batch_store, 'mark_item', interleave)
        fn, args = work.pop()
        fn(*args)
        assert observed == [batch_store.REMOVED_ERROR]
        assert client.get(f'/api/library/{first}').status_code == 200
        assert client.get(f'/api/library/{second}').status_code == 200
        for _ in range(2):
            result = client.get(f'/api/batches/{bid}').json()
            assert (result['status'], result['completed'], result['failed']) == ('done', 2, 1)
            item = result['jobs'][0]
            assert (item['status'], item['library_id'], item['error']) == ('error', '', batch_store.REMOVED_ERROR)
            assert result['failed_sources'] == []
            with zipfile.ZipFile(io.BytesIO(client.get(f'/api/batches/{bid}/download').content)) as archive:
                report = json.loads(archive.read('batch-report.json'))
                assert report['failed'] == 1
                assert len([n for n in archive.namelist() if n.endswith('/transcript.txt')]) == 1
            assert client.get(f'/api/library/{first}/download/txt').status_code == 200
            app.jobs.clear()
            app.batches.clear()
