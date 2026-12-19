"""Offline ASR initialization uses a local snapshot and actionable errors."""
import sys
from types import SimpleNamespace

import pytest
import app


class MissingSnapshot(Exception):
    pass


@pytest.fixture
def runtime(monkeypatch):
    calls = []
    results = []
    def load(size, **options):
        calls.append((size, options))
        result = results.pop(0) if results else object()
        if isinstance(result, Exception):
            raise result
        return result
    monkeypatch.setitem(sys.modules, "onnxruntime", SimpleNamespace(disable_telemetry_events=lambda: None))
    monkeypatch.setitem(sys.modules, "faster_whisper", SimpleNamespace(WhisperModel=load))
    monkeypatch.setitem(sys.modules, "huggingface_hub.errors", SimpleNamespace(LocalEntryNotFoundError=MissingSnapshot))
    monkeypatch.delenv("LINKSCRIBE_DEVICE", raising=False)
    monkeypatch.delenv("HF_HUB_OFFLINE", raising=False)
    app._whisper_model.cache_clear()
    yield calls, results
    app._whisper_model.cache_clear()


@pytest.mark.parametrize("value", ["1", "ON", "yes", "True"])
def test_explicit_offline_model_does_not_request_network(runtime, monkeypatch, value):
    calls, _ = runtime
    monkeypatch.setenv("HF_HUB_OFFLINE", value)
    first = app._whisper_model("tiny")
    assert app._whisper_model("tiny") is first
    assert calls == [("tiny", {"device": "cpu", "compute_type": "int8", "local_files_only": True})]


@pytest.mark.parametrize("value", [None, "0", "false", ""])
def test_normal_model_acquisition_is_unchanged(runtime, monkeypatch, value):
    calls, _ = runtime
    if value is not None:
        monkeypatch.setenv("HF_HUB_OFFLINE", value)
    app._whisper_model("small")
    assert calls == [("small", {"device": "cpu", "compute_type": "int8"})]


def test_missing_offline_snapshot_is_actionable_and_next_model_can_load(runtime, monkeypatch):
    calls, results = runtime
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    failure = MissingSnapshot("private cache location")
    results.append(failure)
    with pytest.raises(app.ReadableError, match="selected speech model \\(base\\) is not cached") as caught:
        app._whisper_model("base")
    assert caught.value.__cause__ is failure
    assert "private cache location" not in str(caught.value)
    assert app._whisper_model.cache_info().currsize == 0
    assert app._whisper_model("tiny") is not None
    assert [size for size, _ in calls] == ["base", "tiny"]


def test_other_offline_loading_error_is_not_mislabeled_as_missing(runtime, monkeypatch):
    _, results = runtime
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    failure = RuntimeError("invalid model weights")
    results.append(failure)
    with pytest.raises(RuntimeError) as caught:
        app._whisper_model("small")
    assert caught.value is failure


def test_offline_cuda_options_are_preserved(runtime, monkeypatch):
    calls, _ = runtime
    monkeypatch.setenv("HF_HUB_OFFLINE", "TRUE")
    monkeypatch.setenv("LINKSCRIBE_DEVICE", "CUDA")
    app._whisper_model("large-v3-turbo")
    assert calls == [("large-v3-turbo", {"device": "cuda", "compute_type": "float16", "local_files_only": True})]


def test_missing_online_snapshot_has_actionable_error_and_can_retry(runtime):
    calls, results = runtime
    failure = MissingSnapshot('private network or cache location')
    results.append(failure)
    with pytest.raises(app.ReadableError, match=r'selected speech model \(tiny\).*unavailable') as caught:
        app._whisper_model('tiny')
    assert caught.value.__cause__ is failure
    assert 'private' not in str(caught.value)
    assert app._whisper_model.cache_info().currsize == 0
    assert app._whisper_model('tiny') is not None
    assert calls == [('tiny', {'device': 'cpu', 'compute_type': 'int8'})] * 2


def test_other_online_failure_is_not_mislabeled(runtime):
    _, results = runtime
    failure = RuntimeError('invalid native weights')
    results.append(failure)
    with pytest.raises(RuntimeError) as caught:
        app._whisper_model('tiny')
    assert caught.value is failure
