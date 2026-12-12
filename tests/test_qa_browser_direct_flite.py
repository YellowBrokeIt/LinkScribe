"""Real native fixture generation; no ASR or browser pass claimed here."""
import ctypes
import hashlib
import os
import shutil
import subprocess
import wave
import pytest
import qa_browser_direct_flite as candidate
import smoke_browser as original


def require_native():
    try:
        ctypes.CDLL('libflite.so.1')
        ctypes.CDLL('libflite_cmu_us_slt.so.1')
    except OSError as exc:
        if os.environ.get('LINKSCRIBE_REQUIRE_NATIVE_FLITE') == '1':
            pytest.fail(f'Required native Flite unavailable: {exc}')
        pytest.skip('Native Linux Flite library unavailable in ordinary unit matrix')


def pcm(path):
    with wave.open(str(path), 'rb') as handle:
        return handle.getparams(), handle.readframes(handle.getnframes())


def test_direct_native_fixture(tmp_path):
    require_native()
    path = tmp_path / 'native.wav'
    result = candidate.make_audio(path)
    params, data = pcm(path)
    assert (params.nchannels, params.sampwidth, params.framerate) == (1, 2, 16000)
    assert 5 < result['seconds'] < 15
    assert result['text'] == original.SPEECH
    assert result['sha256'] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert result['pcm_sha256'] == hashlib.sha256(data).hexdigest()
    with pytest.raises(FileExistsError):
        candidate.make_audio(path)


def test_same_pcm_as_original_ffmpeg_slt(tmp_path):
    require_native()
    if not shutil.which('ffmpeg'):
        pytest.skip('Original FFmpeg comparator unavailable')
    filters = subprocess.run(['ffmpeg', '-hide_banner', '-filters'], capture_output=True, text=True, timeout=10, check=True)
    if not any(' flite ' in line for line in filters.stdout.splitlines()):
        pytest.skip('Original FFmpeg lacks the flite filter')
    a, b = tmp_path / 'old.wav', tmp_path / 'new.wav'
    original.make_audio(a)
    candidate.make_audio(b)
    assert pcm(a) == pcm(b)


def test_native_failure_is_not_stubbed(monkeypatch, tmp_path):
    def fail(*args, **kwargs):
        raise TimeoutError('native synthesis unavailable')
    monkeypatch.setattr(candidate.subprocess, 'run', fail)
    with pytest.raises(TimeoutError):
        candidate.make_audio(tmp_path / 'unavailable.wav')


def test_missing_native_library_fails_required_job(monkeypatch):
    def unavailable(*args):
        raise OSError('native library absent')
    monkeypatch.setattr(ctypes, 'CDLL', unavailable)
    monkeypatch.setenv('LINKSCRIBE_REQUIRE_NATIVE_FLITE', '1')
    with pytest.raises(pytest.fail.Exception, match='Required native Flite unavailable'):
        require_native()
    monkeypatch.delenv('LINKSCRIBE_REQUIRE_NATIVE_FLITE')
    with pytest.raises(pytest.skip.Exception, match='ordinary unit matrix'):
        require_native()
