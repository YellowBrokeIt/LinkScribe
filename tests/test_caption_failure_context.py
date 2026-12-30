"""Preserve actionable caption diagnostics through link and batch outcomes."""
import io
import zipfile

import pytest
from fastapi.testclient import TestClient

import app
import library
from test_caption_admission import Track, cue, install


URL = 'https://www.youtube.com/watch?v=abcdefghijk'
OTHER = 'https://www.youtube.com/watch?v=lmnopqrstuv'


@pytest.fixture
def site(monkeypatch, tmp_path):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    monkeypatch.setattr(app.pool, 'submit', lambda fn, *args: fn(*args))
    return TestClient(app.app)


@pytest.mark.parametrize('track,reason', [
    (Track('en', [cue(start=-1)]), 'invalid timestamps'),
    (Track('en', [cue(start=7199, duration=2)]), '2-hour limit'),
    (Track('en', [cue(text='x'*25001)]), 'supported transcript size'),
    (Track('en', [cue(' ')]), 'caption track is empty'),
])
def test_caption_only_reports_local_admission_failure(site, monkeypatch, track, reason):
    install(monkeypatch, track)
    monkeypatch.setattr(app, '_download_source_audio', lambda *args: pytest.fail('captions-only attempted audio'))
    response = site.post('/api/link', data={'url': URL, 'consent': 'true', 'mode': 'captions'})
    assert response.status_code == 200, response.text
    job = site.get('/api/jobs/' + response.json()['id']).json()
    assert job['status'] == 'error' and reason in job['error']
    assert library.get(response.json()['id']) is None


@pytest.mark.parametrize('mode', ['captions', 'smart'])
def test_unknown_caption_error_never_leaks_provider_details(site, monkeypatch, mode):
    install(monkeypatch, Track('en', error=RuntimeError('private-token=not-public')))
    attempts = []
    def fail(*args):
        attempts.append('audio')
        raise app.ReadableError('Audio unavailable.')
    monkeypatch.setattr(app, '_download_source_audio', fail)
    response = site.post('/api/link', data={'url': URL, 'consent': 'true', 'mode': mode})
    job = site.get('/api/jobs/' + response.json()['id']).json()
    assert job['status'] == 'error' and 'private-token' not in job['error']
    assert attempts == (['audio'] if mode == 'smart' else [])
    if mode == 'smart':
        assert 'Caption access failed' in job['error'] and 'Audio unavailable.' in job['error']


def test_smart_success_still_uses_normal_audio_workflow(site, monkeypatch):
    install(monkeypatch, Track('en', [cue(start=-1)]))
    monkeypatch.setattr(app, '_download_source_audio', lambda *args: ('owned.wav', 'Owned audio'))
    monkeypatch.setattr(app, '_recognize_job_audio', lambda *args, **kwargs: app.RecognitionResult(
        [{'start': 0, 'end': 1, 'text': 'Actual source text.'}], 'en'))
    response = site.post('/api/link', data={'url': URL, 'consent': 'true', 'mode': 'smart'})
    assert response.status_code == 200, response.text
    identifier = response.json()['id']
    assert site.get('/api/jobs/' + identifier).json()['status'] == 'done'
    assert library.get(identifier)['method'] == 'local_audio_ai'


def test_smart_batch_durable_error_preserves_both_attempts(site, monkeypatch):
    install(monkeypatch, Track('en', [cue(start=-1)]))
    def acquire(job_id, source):
        if source.url == URL:
            raise app.ReadableError('Audio unavailable.')
        return 'owned.wav', 'Owned audio'
    monkeypatch.setattr(app, '_download_source_audio', acquire)
    monkeypatch.setattr(app, '_recognize_job_audio', lambda *args, **kwargs: app.RecognitionResult(
        [{'start': 0, 'end': 1, 'text': 'Second source.'}], 'en'))
    response = site.post('/api/batch', data={'urls': URL+'\n'+OTHER, 'consent': 'true', 'mode': 'smart'})
    assert response.status_code == 200, response.text
    identifier = response.json()['id']
    app.jobs.clear(); app.batches.clear()
    with TestClient(app.app) as restarted:
        result = restarted.get('/api/batches/' + identifier).json()
        assert result['failed'] == 1 and result['completed'] == 2
        assert 'invalid timestamps' in result['jobs'][0]['error'] and 'Audio unavailable.' in result['jobs'][0]['error']
        assert result['jobs'][1]['status'] == 'done'
        with zipfile.ZipFile(io.BytesIO(restarted.get('/api/batches/'+identifier+'/download').content)) as archive:
            report = archive.read('batch-report.json').decode()
            assert 'invalid timestamps' in report and 'Audio unavailable.' in report
            assert any(n.endswith('/transcript.txt') for n in archive.namelist())


def test_smart_recognition_error_also_retains_caption_reason(site, monkeypatch):
    install(monkeypatch, Track('el', [cue('Greek')]))
    monkeypatch.setattr(app, '_download_source_audio', lambda *args: ('owned.wav', 'Owned audio'))
    def fail(*args, **kwargs):
        raise app.ReadableError('No decodable speech.')
    monkeypatch.setattr(app, '_recognize_job_audio', fail)
    response = site.post('/api/link', data={'url': URL, 'consent': 'true', 'mode': 'smart', 'language': 'en'})
    assert response.status_code == 200
    job = site.get('/api/jobs/' + response.json()['id']).json()
    assert job['status'] == 'error' and 'selected language' in job['error'] and 'No decodable speech.' in job['error']


def test_audio_only_error_has_no_caption_attempt(site, monkeypatch):
    monkeypatch.setattr(app, '_captions', lambda *args: pytest.fail('audio-only attempted captions'))
    def fail(*args):
        raise app.ReadableError('Audio unavailable.')
    monkeypatch.setattr(app, '_download_source_audio', fail)
    response = site.post('/api/link', data={'url': URL, 'consent': 'true', 'mode': 'audio'})
    assert response.status_code == 200
    job = site.get('/api/jobs/' + response.json()['id']).json()
    assert job['status'] == 'error' and job['error'] == 'Audio unavailable.'
