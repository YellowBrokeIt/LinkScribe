"""Check model ownership at the real recognition entry point without downloads."""
from functools import lru_cache
from pathlib import Path
import sys
from types import SimpleNamespace
import weakref

import pytest
import app


@pytest.mark.parametrize("retry", [False, True])
@pytest.mark.parametrize("speaker_timing", [False, True])
def test_previous_speaker_encoder_released_before_next_decode(monkeypatch, retry, speaker_timing):
    class Model:
        def __init__(self):
            self.cycle = self

    whisper = lru_cache(maxsize=1)(Model)
    speaker = lru_cache(maxsize=1)(Model)
    vad = lru_cache(maxsize=1)(Model)
    refs = [weakref.ref(cache()) for cache in (whisper, speaker, vad)]
    monkeypatch.setattr(app, "_whisper_model", whisper, raising=False)
    monkeypatch.setitem(sys.modules, "diarization", SimpleNamespace(_encoder=speaker))
    monkeypatch.setitem(sys.modules, "faster_whisper.vad", SimpleNamespace(get_vad_model=vad))
    stop = app.ReadableError("controlled end of decode")
    observed = []

    def decode(path, *, sampling_rate):
        observed.append((speaker.cache_info().currsize, refs[1]() is None,
                         whisper.cache_info().currsize, vad.cache_info().currsize,
                         refs[0]() is not None, refs[2]() is not None))
        raise stop

    monkeypatch.setattr(app, "_decode_bounded_audio", decode, raising=False)
    with pytest.raises(app.ReadableError) as caught:
        app._recognize(Path("owned.wav"), "en", "small", speaker_timing=speaker_timing,
                       timestamp_retry=retry)
    assert caught.value is stop
    assert observed == [(0, True, 1, 1, True, True)]
    # A later speaker stage can recreate its encoder; the next recognition
    # entry must release that new object as well, even after an earlier failure.
    refs[1] = weakref.ref(speaker())
    with pytest.raises(app.ReadableError):
        app._recognize(Path("owned.wav"), "el", "small")
    assert observed[-1] == (0, True, 1, 1, True, True)


def test_missing_speaker_backend_does_not_import_or_collect(monkeypatch):
    whisper = lru_cache(maxsize=1)(object)
    vad = lru_cache(maxsize=1)(object)
    whisper(), vad()
    monkeypatch.setattr(app, "_whisper_model", whisper, raising=False)
    monkeypatch.delitem(sys.modules, "diarization", raising=False)
    monkeypatch.setitem(sys.modules, "faster_whisper.vad", SimpleNamespace(get_vad_model=vad))
    monkeypatch.setattr(app.gc, "collect", lambda: pytest.fail("Unexpected collection"))
    stop = app.ReadableError("controlled end of decode")

    def decode(*args, **kwargs):
        assert "diarization" not in sys.modules
        assert whisper.cache_info().currsize == vad.cache_info().currsize == 1
        raise stop

    monkeypatch.setattr(app, "_decode_bounded_audio", decode, raising=False)
    with pytest.raises(app.ReadableError) as caught:
        app._recognize(Path("owned.wav"), "auto", "small")
    assert caught.value is stop
