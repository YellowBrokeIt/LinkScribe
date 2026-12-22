"""Exercise both model handoffs in the same serialized recognition sequence."""
from functools import lru_cache
from pathlib import Path
import sys
from types import SimpleNamespace
import weakref

import pytest
import app


@pytest.mark.parametrize("offline", [False, True])
@pytest.mark.parametrize("missing_replacement", [False, True])
def test_sequential_audio_model_ownership(monkeypatch, offline, missing_replacement):
    events = []
    speech_refs = []
    speaker_refs = []

    class MissingModel(Exception):
        pass

    class Model:
        def __init__(self, size):
            self.size = size
            self.cycle = self

        def transcribe(self, audio, **kwargs):
            events.append(("recognize", self.size))
            # Stop before native inference; do not retain the traceback or model.
            raise app.ReadableError("controlled inference boundary")

    class Audio:
        def __len__(self):
            return 16000

        def any(self):
            return True

    speaker = lru_cache(maxsize=1)(lambda: Model("speaker"))
    vad = lru_cache(maxsize=1)(lambda: Model("vad"))
    vad_ref = weakref.ref(vad())
    loader = app._whisper_model
    loader.cache_clear()
    monkeypatch.setenv("LINKSCRIBE_DEVICE", "cpu")
    monkeypatch.setenv("HF_HUB_OFFLINE", "1" if offline else "0")
    monkeypatch.setitem(sys.modules, "onnxruntime", SimpleNamespace(disable_telemetry_events=lambda: None))
    monkeypatch.setitem(sys.modules, "huggingface_hub.errors", SimpleNamespace(LocalEntryNotFoundError=MissingModel))
    monkeypatch.setitem(sys.modules, "diarization", SimpleNamespace(_encoder=speaker))
    monkeypatch.setitem(sys.modules, "faster_whisper.vad", SimpleNamespace(get_vad_model=vad))
    monkeypatch.setattr(app, "_with_bounded_whisper_frontend", lambda engine: engine)

    def construct(size, **kwargs):
        events.append(("construct", size, loader.cache_info().currsize,
                       all(ref() is None for ref in speech_refs),
                       all(ref() is None for ref in speaker_refs)))
        if size == "small" and missing_replacement:
            raise MissingModel("controlled missing snapshot")
        model = Model(size)
        speech_refs.append(weakref.ref(model))
        return model

    def decode(path, *, sampling_rate):
        events.append(("decode", speaker.cache_info().currsize,
                       all(ref() is None for ref in speaker_refs)))
        assert sampling_rate == 16000
        return Audio()

    monkeypatch.setitem(sys.modules, "faster_whisper", SimpleNamespace(WhisperModel=construct))
    monkeypatch.setattr(app, "_decode_bounded_audio", decode)

    def recognize(size, message="controlled inference boundary"):
        with pytest.raises(app.ReadableError, match=message):
            app._recognize(Path("owned.wav"), "en", size)

    try:
        speaker_refs.append(weakref.ref(speaker()))
        recognize("tiny")
        recognize("tiny")  # same-size reuse
        recognize("small", "selected speech model" if missing_replacement else "controlled inference boundary")
        recognize("tiny")  # recovery after size switch, including failed load
        app._release_audio_models(recognizer_only=True)  # handoff to speaker stage
        assert all(ref() is None for ref in speech_refs)
        speaker_refs.append(weakref.ref(speaker()))
        recognize("tiny")  # next job releases outgoing speaker before decode
        assert [e for e in events if e[0] == "construct"] == [
            ("construct", "tiny", 0, True, True),
            ("construct", "small", 0, True, True),
            ("construct", "tiny", 0, True, True),
            ("construct", "tiny", 0, True, True),
        ]
        assert [e for e in events if e[0] == "decode"] == [("decode", 0, True)] * 5
        assert vad_ref() is not None  # retained through audio-only transitions
        app._release_audio_models()  # text AI handoff releases all audio caches
        assert all(ref() is None for ref in speech_refs + speaker_refs)
        assert vad_ref() is None
    finally:
        loader.cache_clear()
        speaker.cache_clear()
        vad.cache_clear()
