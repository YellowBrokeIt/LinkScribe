"""An inconsistent terminal journal remains visible and downloadable."""
import io
import json
import zipfile

import pytest
from fastapi.testclient import TestClient

import app
import batch_store
import library

BID = 'a' * 32
IDS = ['1' * 32, '2' * 32]
SOURCE = 'https://vimeo.com/12345678'
MESSAGE = 'Saved batch is marked complete but contains unfinished items; stored batch data was not changed.'


@pytest.mark.parametrize('pending', ['queued', 'working'])
@pytest.mark.parametrize('cached', [False, True])
def test_incomplete_terminal_visible(monkeypatch, tmp_path, pending, cached):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    monkeypatch.setattr(app, '_cleanup_expired', lambda: None)
    batch_store.create(BID, [dict(id=IDS[0], source=SOURCE, title='Ελληνικά'),
                            dict(id=IDS[1], source='https://vimeo.com/12345679', title='Pending')], {})
    library.save(IDS[0], SOURCE, 'Ελληνικά', 'el', 'local_audio_ai',
                 [{'start': 0.0, 'end': 1.0, 'text': 'Καλημέρα'}])
    batch_store.mark_item(IDS[0], 'done', library_id=IDS[0])
    if pending == 'working':
        batch_store.mark_item(IDS[1], pending)
    batch_store.mark_batch(BID, 'done')
    if cached:
        app.jobs[IDS[1]] = app.Job(IDS[1], tmp_path / IDS[1], 'https://vimeo.com/12345679',
                                   status='done', title='Stale', stage='Stale',
                                   library_id=IDS[1], batch_id=BID)
        app.batches[BID] = app.Batch(BID, tmp_path / BID, IDS, status='done', stage='Stale complete')
    before = batch_store.get(BID)
    client = TestClient(app.app)
    history = client.get('/api/batches').json()['items'][0]
    detail = client.get(f'/api/batches/{BID}').json()
    download = client.get(f'/api/batches/{BID}/download')
    assert download.status_code == 200
    with zipfile.ZipFile(io.BytesIO(download.content)) as archive:
        report = json.loads(archive.read('batch-report.json'))
        assert archive.read('01_11111111/transcript.txt').decode().strip() == 'Καλημέρα'
        assert report['batch_status'] == 'done'  # original journal status
        assert report['unfinished'] == 1
    assert batch_store.get(BID) == before
    assert history['status'] == detail['status'] == 'error'
    assert history['completed'] == detail['completed'] == 1
    assert detail['jobs'][1]['status'] == pending
    assert detail['jobs'][1]['library_id'] == ''
    assert detail['stage'] == MESSAGE
    assert detail['failed_sources'] == []
    assert report['batch_status_warning'] == MESSAGE


@pytest.mark.parametrize('parent', ['queued', 'working', 'done', 'error'])
def test_normal_parent_projection_unchanged(monkeypatch, tmp_path, parent):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    monkeypatch.setattr(app, '_cleanup_expired', lambda: None)
    batch_store.create(BID, [dict(id=IDS[0], source=SOURCE, title='One')], {})
    if parent == 'done':
        batch_store.mark_item(IDS[0], 'error', error='Provider denied access')
    batch_store.mark_batch(BID, parent)
    client = TestClient(app.app)
    assert client.get('/api/batches').json()['items'][0]['status'] == parent
    assert client.get(f'/api/batches/{BID}').json()['status'] == parent
