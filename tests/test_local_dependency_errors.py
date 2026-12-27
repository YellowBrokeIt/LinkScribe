"""Installation errors must not be reported as bad media or restricted links."""
import io
import sys
import wave
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import app
import library


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    monkeypatch.setattr(app.pool, 'submit', lambda fn, *args: fn(*args))
    with TestClient(app.app) as client:
        yield client


def job_error(client, response):
    assert response.status_code == 200, response.text
    job = client.get('/api/jobs/' + response.json()['id']).json()
    assert job['status'] == 'error', job
    assert not job['library_id']
    return job['error']


def test_valid_upload_missing_decoder(client, monkeypatch):
    recording = io.BytesIO()
    with wave.open(recording, 'wb') as wav:
        wav.setparams((1, 2, 16000, 0, 'NONE', 'not compressed'))
        wav.writeframes(b'\x00\x01' * 16000)
    monkeypatch.setitem(sys.modules, 'av', None)
    error = job_error(client, client.post('/api/upload', data={'consent': 'true'},
        files={'file': ('owned.wav', recording.getvalue(), 'audio/wav')}))
    assert 'PyAV' in error and 'requirements.txt' in error
    assert 'Cannot open this media file' not in error


@pytest.mark.parametrize('mode,missing,expected', [
    ('captions', 'youtube_transcript_api', 'youtube-transcript-api'),
    ('audio', 'yt_dlp', 'yt-dlp'),
    ('smart', 'youtube_transcript_api', 'yt-dlp'),
])
def test_link_dependency_error(client, monkeypatch, mode, missing, expected):
    monkeypatch.setitem(sys.modules, missing, None)
    monkeypatch.setitem(sys.modules, 'yt_dlp', None)
    error = job_error(client, client.post('/api/link', data={
        'consent': 'true', 'mode': mode, 'url': 'https://www.youtube.com/watch?v=HOfdboHvshg'}))
    assert expected in error and 'requirements.txt' in error


@pytest.mark.parametrize('name', ['onnxruntime', 'faster_whisper'])
def test_missing_recognition_runtime(monkeypatch, name):
    monkeypatch.setitem(sys.modules, 'onnxruntime', SimpleNamespace(disable_telemetry_events=lambda: None))
    monkeypatch.setitem(sys.modules, name, None)
    app._whisper_model.cache_clear()
    with pytest.raises(app.ReadableError, match='speech recognition.*requirements.txt'):
        app._whisper_model('tiny')
    assert app._whisper_model.cache_info().currsize == 0


def test_decode_missing_dependency(monkeypatch):
    monkeypatch.setitem(sys.modules, 'av', None)
    with pytest.raises(app.ReadableError, match='PyAV.*requirements.txt'):
        app._decode_bounded_audio('owned.wav')


def test_media_error_stays_media_error(monkeypatch):
    def fail(_):
        raise OSError('private local path')
    monkeypatch.setitem(sys.modules, 'av', SimpleNamespace(open=fail))
    with pytest.raises(app.ReadableError, match='Cannot open this media file') as caught:
        app._check_uploaded_duration(app.Path('owned.wav'))
    assert 'private' not in str(caught.value)
