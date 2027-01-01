"""Required ASR package discovery is not equivalent to native inference."""
import importlib
from importlib.machinery import PathFinder
import json
import sys

import pytest

import diagnostics


# Faster Whisper v1.2.1's published requirements plus the recognizer itself.
CORE = ("faster_whisper", "av", "ctranslate2", "onnxruntime", "tokenizers",
        "huggingface_hub", "tqdm")


@pytest.fixture
def isolated_installation(monkeypatch, tmp_path):
    packages = tmp_path / "packages"
    packages.mkdir()
    for name in CORE:
        (packages / (name + ".py")).write_text("raise RuntimeError('must not import')\n")
    original_available = diagnostics._module_available
    original_find = importlib.util.find_spec

    def isolated_find(name):
        if name in CORE:
            return PathFinder.find_spec(name, [str(packages)])
        return original_find(name)

    monkeypatch.setattr(importlib.util, "find_spec", isolated_find)
    monkeypatch.setattr(diagnostics, "_module_available",
                        lambda name: original_available(name) if name in CORE else True)
    monkeypatch.setattr(diagnostics, "runtime_details", lambda: {"supported": True})
    monkeypatch.setattr(diagnostics.shutil, "which", lambda name: "/bin/ffmpeg")
    monkeypatch.setattr(diagnostics, "local_ollama_json", lambda *_a, **_kw: {"models": [{"name": "qwen3:4b"}]})
    monkeypatch.setattr(diagnostics, "speaker_cache_dir", lambda: tmp_path / "private-cache")
    monkeypatch.setenv("LINKSCRIBE_TRANSLATION_BACKEND", "ollama")
    monkeypatch.setenv("LINKSCRIBE_OLLAMA_MODEL", "qwen3:4b")
    monkeypatch.setenv("LINKSCRIBE_TRANSLATION_MODEL", "qwen3:4b")
    monkeypatch.setenv("LINKSCRIBE_SPEAKER_BACKEND", "speechbrain")
    monkeypatch.setenv("HF_TOKEN", "fixture-secret-not-for-display")
    return packages


@pytest.mark.parametrize("missing", CORE)
@pytest.mark.parametrize("backend", ["speechbrain", "pyannote"])
def test_missing_asr_requirement_not_ready(isolated_installation, missing, backend, monkeypatch):
    monkeypatch.setenv("LINKSCRIBE_SPEAKER_BACKEND", backend)
    (isolated_installation / (missing + ".py")).unlink()
    result = diagnostics.report()
    assert result["libraries"].get(missing) is False
    warning = next((w for w in result["warnings"] if "core speech packages" in w), "")
    assert "requirements.txt" in warning and missing in warning
    assert result["speakers_configured"] is False
    assert result["speakers"]["dependencies_available"] is False
    assert result["speakers"]["inference_verified"] is False
    assert result["ollama"]["model_available"] is True
    assert result["translation"]["model_available"] is True
    assert "fixture-secret-not-for-display" not in json.dumps(result)


@pytest.mark.parametrize("backend", ["speechbrain", "pyannote"])
def test_complete_discovery_is_not_inference(isolated_installation, backend, monkeypatch):
    monkeypatch.setenv("LINKSCRIBE_SPEAKER_BACKEND", backend)
    before = set(sys.modules)
    result = diagnostics.report()
    assert all(result["libraries"].get(name) is True for name in CORE)
    assert not any("core speech packages" in warning for warning in result["warnings"])
    assert result["speakers_configured"] is True
    assert result["speakers"]["inference_verified"] is False
    assert not set(CORE).intersection(set(sys.modules) - before)


def test_multiple_missing_dependencies_are_all_named(isolated_installation):
    for name in ("onnxruntime", "tokenizers", "huggingface_hub"):
        (isolated_installation / (name + ".py")).unlink()
    result = diagnostics.report()
    warnings = [w for w in result["warnings"] if "core speech packages" in w]
    assert len(warnings) == 1
    assert all(name in warnings[0] for name in ("onnxruntime", "tokenizers", "huggingface_hub"))
    assert "private-cache" not in json.dumps(result)
