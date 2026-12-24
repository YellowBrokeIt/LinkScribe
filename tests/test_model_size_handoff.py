"""The serialized inference worker must not retain an old size during model loading."""
import sys
from functools import lru_cache
from types import SimpleNamespace
import weakref

import pytest
import app


@pytest.mark.parametrize("offline", [False, True])
@pytest.mark.parametrize("failed_switch", [False, True])
def test_model_size_handoff(monkeypatch, offline, failed_switch):
    class Model:
        def __init__(self):
            self.cycle = self

    class MissingModel(Exception):
        pass

    old = []
    observations = []
    vad = lru_cache(maxsize=1)(Model)
    speaker = lru_cache(maxsize=1)(Model)
    vad(), speaker()
    loader = app._whisper_model
    loader.cache_clear()
    monkeypatch.setenv("LINKSCRIBE_DEVICE", "cpu")
    monkeypatch.setenv("HF_HUB_OFFLINE", "1" if offline else "0")
    monkeypatch.setitem(sys.modules, "onnxruntime", SimpleNamespace(disable_telemetry_events=lambda: None))
    monkeypatch.setitem(sys.modules, "huggingface_hub.errors", SimpleNamespace(LocalEntryNotFoundError=MissingModel))
    monkeypatch.setitem(sys.modules, "faster_whisper.vad", SimpleNamespace(get_vad_model=vad))
    monkeypatch.setitem(sys.modules, "diarization", SimpleNamespace(_encoder=speaker))
    monkeypatch.setattr(app, "_with_bounded_whisper_frontend", lambda engine: engine)

    def construct(size, **kwargs):
        observations.append((size, loader.cache_info().currsize,
                             all(ref() is None for ref in old), kwargs))
        if size == "small" and failed_switch:
            raise MissingModel("controlled missing snapshot")
        return Model()

    monkeypatch.setitem(sys.modules, "faster_whisper", SimpleNamespace(WhisperModel=construct))
    try:
        old.append(weakref.ref(loader("tiny")))
        assert loader("tiny") is old[0]()  # compatible cache hit: no construction
        assert len(observations) == 1
        if failed_switch:
            with pytest.raises(app.ReadableError):
                loader("small")
            assert loader.cache_info().currsize == 0
            assert old[0]() is None
            loader("tiny")  # reload remains possible after failed switch
        else:
            old.append(weakref.ref(loader("small")))
            assert loader("small") is old[-1]()
            loader("tiny")  # also release the second size before construction
        assert [x[:3] for x in observations] == [("tiny", 0, True), ("small", 0, True), ("tiny", 0, True)]
        expected = {"device": "cpu", "compute_type": "int8"}
        if offline:
            expected["local_files_only"] = True
        assert all(x[3] == expected for x in observations)
        assert vad.cache_info().currsize == speaker.cache_info().currsize == 1
    finally:
        loader.cache_clear()
