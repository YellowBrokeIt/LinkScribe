"""Media unlink failures must not hide a saved transcript or abort later batch items."""
import io
import json
from pathlib import Path
import zipfile

import pytest
from fastapi.testclient import TestClient

import app
import batch_store
import library

FIRST = 'https://vimeo.com/12345671'
SECOND = 'https://vimeo.com/12345672'
SEGMENTS = [{'start': 0.0, 'end': 1.0, 'text': 'Original speech.'}]


@pytest.fixture
def site(monkeypatch, tmp_path):
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    # Invoke the real worker and durable journal in the submitting thread.
    monkeypatch.setattr(app.pool, 'submit', lambda fn, *args: fn(*args))
    original_unlink = Path.unlink

    def unlink(path, *args, **kwargs):
        if path.name in {'input.wav', 'audio.blocked'}:
            raise PermissionError('private local storage details')
        return original_unlink(path, *args, **kwargs)

    monkeypatch.setattr(Path, 'unlink', unlink)
    return TestClient(app.app)


def test_upload_cleanup_failure_is_visible_and_saved(site, monkeypatch):
    def process(job_id, path, *args):
        # The primary upload cannot be removed, but a second temporary file can.
        (path.parent / 'audio.extra').write_bytes(b'temporary media')
        app._write_exports(job_id, SEGMENTS, 'en', 'local_audio_ai',
                           processing_metadata={'warnings': ['Existing warning.']})

    monkeypatch.setattr(app, '_process_upload', process)
    response = site.post('/api/upload', files={'file': ('clip.wav', b'fake audio')},
                         data={'consent': 'true'})
    assert response.status_code == 200
    identifier = response.json()['id']
    status = site.get(f'/api/jobs/{identifier}').json()
    assert status['status'] == 'done'
    assert status['warnings'][0] == 'Existing warning.'
    warning = status['warnings'][1]
    assert 'temporary media' in warning.lower()
    assert 'private local storage details' not in warning
    assert library.get(identifier)['processing_metadata']['warnings'] == status['warnings']
    downloaded = site.get(f'/api/library/{identifier}/download/json').json()
    assert downloaded['processing_metadata']['warnings'] == status['warnings']
    assert downloaded['segments'] == SEGMENTS
    directory = app.DATA_DIR / identifier
    assert (directory / 'input.wav').exists()
    assert not (directory / 'audio.extra').exists()
    # The durable warning remains after dropping all in-memory job state.
    app.jobs.clear()
    assert site.get(f'/api/library/{identifier}').json()['processing_metadata']['warnings'] == status['warnings']


@pytest.mark.parametrize('first_fails', [False, True])
def test_batch_continues_after_media_cleanup_failure(site, monkeypatch, first_fails):
    processed = []

    def process(job_id, source, *args):
        processed.append(source.url)
        directory = app.jobs[job_id].workdir
        if source.url == FIRST:
            (directory / 'audio.blocked').write_bytes(b'cannot remove')
            (directory / 'audio.extra').write_bytes(b'can remove')
            if first_fails:
                raise app.ReadableError('Source refused access.')
        app._write_exports(job_id, SEGMENTS, 'en', 'local_audio_ai')

    monkeypatch.setattr(app, '_process_link', process)
    response = site.post('/api/batch', data={'urls': FIRST + '\n' + SECOND,
                         'mode': 'audio', 'consent': 'true'})
    assert response.status_code == 200
    identifier = response.json()['id']
    assert processed == [FIRST, SECOND]
    saved = batch_store.get(identifier)
    first, second = saved['jobs']
    assert saved['status'] == 'done' and second['status'] == 'done'
    assert first['status'] == ('error' if first_fails else 'done')
    assert library.get(second['id'])['segments'] == SEGMENTS
    directory = app.DATA_DIR / first['id']
    assert (directory / 'audio.blocked').exists()
    assert not (directory / 'audio.extra').exists()
    app.jobs.clear()
    app.batches.clear()
    status = site.get(f'/api/batches/{identifier}').json()
    assert status['completed'] == 2 and status['failed'] == int(first_fails)
    if first_fails:
        assert 'Source refused access.' in status['jobs'][0]['error']
        assert 'temporary media' in status['jobs'][0]['error'].lower()
        assert library.get(first['id']) is None
    else:
        assert 'temporary media' in status['jobs'][0]['warnings'][0].lower()
        assert library.get(first['id'])['segments'] == SEGMENTS
    with zipfile.ZipFile(io.BytesIO(site.get(f'/api/batches/{identifier}/download').content)) as archive:
        report = json.loads(archive.read('batch-report.json'))
        assert report['failed'] == int(first_fails)
        assert sum(name.endswith('/transcript.txt') for name in archive.namelist()) == 2 - int(first_fails)


def test_poll_waits_for_cleanup_warning(site, monkeypatch):
    from threading import Event, Thread

    job = app._new_job('uploaded:clip.wav')
    (job.workdir / 'input.wav').write_bytes(b'temporary media')
    entered, release = Event(), Event()
    original = app._cleanup_job_inputs

    def blocked_cleanup(target):
        entered.set()
        assert release.wait(5)
        return original(target)

    monkeypatch.setattr(app, '_cleanup_job_inputs', blocked_cleanup)
    thread = Thread(target=app._guarded_worker, args=(job.id, app._write_exports,
                    SEGMENTS, 'en', 'local_audio_ai'))
    thread.start()
    try:
        assert entered.wait(5)
        assert library.get(job.id) is not None, 'Durable save still precedes cleanup'
        status = site.get(f'/api/jobs/{job.id}').json()
        assert status['status'] == 'working' and 'Finalizing' in status['stage']
        assert app._active_count() == 1
        assert site.get(f'/api/jobs/{job.id}/download/txt').status_code == 404
    finally:
        release.set()
        thread.join(5)
    assert not thread.is_alive()
    status = site.get(f'/api/jobs/{job.id}').json()
    assert status['status'] == 'done' and 'temporary media' in status['warnings'][0]
    assert app._active_count() == 0
    assert site.get(f'/api/jobs/{job.id}/download/txt').status_code == 200


def test_warning_append_is_idempotent_and_preserves_concurrent_content(site):
    job = app._new_job('uploaded:clip.wav')
    library.save(job.id, job.source, 'Original', 'en', 'local_audio_ai', SEGMENTS,
                 translations={'el': [{'start': 0.0, 'end': 1.0, 'text': 'Κείμενο.'}]},
                 processing_metadata={'warnings': ['Prior warning.'], 'asr': {'model': 'small'}})
    old = library.get(job.id)
    assert library.update_revision(job.id, 'Edited title', SEGMENTS,
                                   expected_updated_at=old['updated_at'])
    before = library.get(job.id)
    assert library.append_processing_warning(job.id, 'Cleanup warning.')
    after = library.get(job.id)
    assert after['updated_at'] > before['updated_at']
    assert after['title'] == 'Edited title' and after['translations'] == old['translations']
    assert after['segments'] == SEGMENTS
    assert after['processing_metadata'] == {'warnings': ['Prior warning.', 'Cleanup warning.'],
                                            'asr': {'model': 'small'}}
    assert library.append_processing_warning(job.id, 'Cleanup warning.')
    assert library.get(job.id) == after
    assert not library.append_processing_warning('f' * 32, 'No record.')
