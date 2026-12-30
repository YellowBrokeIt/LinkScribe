"""An abandoned namespace directory is not an installed runtime package."""
import importlib
from importlib.machinery import PathFinder
import sys

import pytest
from fastapi.testclient import TestClient

import app
import diagnostics


@pytest.mark.parametrize("loaded", [False, True])
def test_empty_top_level_namespace_is_not_a_package(monkeypatch, tmp_path, loaded):
    name = "linkscribe_empty_runtime_probe"
    (tmp_path / name).mkdir()
    monkeypatch.syspath_prepend(str(tmp_path))
    try:
        if loaded:
            importlib.import_module(name)
        assert diagnostics._module_available(name) is False
    finally:
        sys.modules.pop(name, None)


def test_namespace_parent_with_empty_leaf_is_not_available(monkeypatch, tmp_path):
    name = "linkscribe_namespace_parent_probe"
    (tmp_path / name / "audio").mkdir(parents=True)
    monkeypatch.syspath_prepend(str(tmp_path))
    assert diagnostics._module_available(name + ".audio") is False
    assert name not in sys.modules


@pytest.mark.parametrize("namespace_parent", [True, False])
def test_concrete_child_discovered_without_executing_initializer(monkeypatch, tmp_path, namespace_parent):
    name = "linkscribe_concrete_parent_probe"
    directory = tmp_path / name
    (directory / "audio").mkdir(parents=True)
    if not namespace_parent:
        (directory / "__init__.py").write_text("raise RuntimeError('must not import parent')\n")
    (directory / "audio" / "__init__.py").write_text("raise RuntimeError('must not import child')\n")
    monkeypatch.syspath_prepend(str(tmp_path))
    assert diagnostics._module_available(name + ".audio") is True
    assert name not in sys.modules and name + ".audio" not in sys.modules


def test_concrete_top_level_module_is_available_without_import(monkeypatch, tmp_path):
    name = "linkscribe_concrete_runtime_probe"
    (tmp_path / (name + ".py")).write_text("raise RuntimeError('must not import')\n")
    monkeypatch.syspath_prepend(str(tmp_path))
    assert diagnostics._module_available(name) is True
    assert name not in sys.modules


def test_setup_endpoint_exposes_missing_core_and_provider_packages(monkeypatch, tmp_path):
    # Model a partially uninstalled environment using real filesystem specs,
    # without removing anything from the actual interpreter's installation.
    absent = {"faster_whisper", "av", "ctranslate2", "yt_dlp", "youtube_transcript_api", "curl_cffi"}
    for name in absent:
        (tmp_path / name).mkdir()
    (tmp_path / "pyannote" / "audio").mkdir(parents=True)
    original_find = diagnostics.importlib.util.find_spec

    def isolated_find(name):
        if name in absent or name == "pyannote":
            return PathFinder.find_spec(name, [str(tmp_path)])
        return original_find(name)

    monkeypatch.setattr(diagnostics.importlib.util, "find_spec", isolated_find)
    monkeypatch.setenv("LINKSCRIBE_SPEAKER_BACKEND", "pyannote")
    monkeypatch.setenv("HF_TOKEN", "test-token-must-not-leak")
    monkeypatch.setattr(diagnostics, "local_ollama_json", lambda *_args, **_kwargs: {"models": []})
    response = TestClient(app.app).get("/api/diagnostics")
    assert response.status_code == 200
    result = response.json()
    assert all(result["libraries"][name] is False for name in absent | {"pyannote"})
    assert result["speakers_configured"] is False
    warnings = "\n".join(result["warnings"])
    for message in ("core speech packages", "video downloader is missing", "caption reader is missing", "public-video download transport is missing"):
        assert message in warnings
    assert "test-token-must-not-leak" not in response.text
