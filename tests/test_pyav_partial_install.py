"""Importable but incomplete PyAV must not be blamed on owned media."""
import importlib
import io
import sys
import wave
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import app
import library


@pytest.fixture
def namespace_av(tmp_path, monkeypatch):
    # A real namespace-only installation, not merely a failed import.
    (tmp_path / 'av').mkdir()
    monkeypatch.delitem(sys.modules, 'av', raising=False)
    monkeypatch.syspath_prepend(str(tmp_path))
    # Real PyAV may be installed on CI; isolate lookup to this one directory.
    with monkeypatch.context() as lookup:
        lookup.setattr(sys, 'path', [str(tmp_path)])
        module = importlib.import_module('av')
    assert module.__spec__.origin is None
    assert not hasattr(module, 'open')
    monkeypatch.setitem(sys.modules, 'av', module)
    yield module
    sys.modules.pop('av', None)


def test_namespace_upload_duration(namespace_av):
    with pytest.raises(app.LocalDependencyError, match='PyAV.*requirements.txt'):
        app._check_uploaded_duration(app.Path('owned.wav'))


def test_namespace_bounded_decoder(namespace_av):
    with pytest.raises(app.LocalDependencyError, match='PyAV.*requirements.txt'):
        app._decode_bounded_audio('owned.wav')


@pytest.mark.parametrize('missing', ['open', 'resampler', 'fifo', 'error', 'bad_error'])
def test_incomplete_decoder_does_not_open_media(monkeypatch, missing):
    def unexpected(*args, **kwargs):
        pytest.fail('must not start decoding with an incomplete runtime')

    av = SimpleNamespace(open=unexpected,
        audio=SimpleNamespace(resampler=SimpleNamespace(AudioResampler=unexpected),
                              fifo=SimpleNamespace(AudioFifo=unexpected)),
        error=SimpleNamespace(InvalidDataError=ValueError))
    if missing == 'open':
        av.open = None
    elif missing in {'resampler', 'fifo'}:
        delattr(av.audio, missing)
    elif missing == 'error':
        del av.error
    else:
        av.error.InvalidDataError = None
    monkeypatch.setitem(sys.modules, 'av', av)
    with pytest.raises(app.LocalDependencyError, match='PyAV.*requirements.txt'):
        app._decode_bounded_audio('owned.wav')


def test_duration_missing_time_base(monkeypatch):
    class Media:
        duration = 1000000

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

    monkeypatch.setitem(sys.modules, 'av', SimpleNamespace(open=lambda _: Media()))
    with pytest.raises(app.LocalDependencyError, match='PyAV.*requirements.txt'):
        app._check_uploaded_duration(app.Path('owned.wav'))


def test_media_open_failure_remains_media_error(monkeypatch):
    def bad_media(_):
        raise OSError('private native diagnostic')

    monkeypatch.setitem(sys.modules, 'av', SimpleNamespace(open=bad_media))
    with pytest.raises(app.ReadableError, match='Cannot open this media file') as caught:
        app._check_uploaded_duration(app.Path('owned.wav'))
    assert not isinstance(caught.value, app.LocalDependencyError)
    assert 'private' not in str(caught.value)


def test_http_owned_upload_with_namespace_decoder(namespace_av, tmp_path, monkeypatch):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    monkeypatch.setattr(app.pool, 'submit', lambda fn, *args: fn(*args))
    recording = io.BytesIO()
    with wave.open(recording, 'wb') as wav:
        wav.setparams((1, 2, 16000, 0, 'NONE', 'not compressed'))
        wav.writeframes(b'\x00\x01' * 16000)
    with TestClient(app.app) as client:
        response = client.post('/api/upload', data={'consent': 'true'},
            files={'file': ('owned.wav', recording.getvalue(), 'audio/wav')})
        assert response.status_code == 200, response.text
        job = client.get('/api/jobs/' + response.json()['id']).json()
    assert job['status'] == 'error', job
    assert 'PyAV' in job['error'] and 'requirements.txt' in job['error']
    assert 'Cannot open this media file' not in job['error']
    assert not job['library_id']
    assert not list((tmp_path / 'jobs').rglob('*.wav'))
