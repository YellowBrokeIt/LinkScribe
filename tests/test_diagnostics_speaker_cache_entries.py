"""Read-only setup diagnostics distinguish incomplete and damaged speaker caches."""
import json
import os

import pytest

import diagnostics


FILES = ("hyperparams.yaml", "embedding_model.ckpt", "classifier.ckpt",
         "mean_var_norm_emb.ckpt", "label_encoder.ckpt")


@pytest.fixture
def cache(monkeypatch, tmp_path):
    root = tmp_path / "private-cache-location"
    monkeypatch.setattr(diagnostics, "speaker_cache_dir", lambda: root)
    monkeypatch.setattr(diagnostics, "speaker_backend", lambda: "speechbrain")
    monkeypatch.setattr(diagnostics, "translation_backend", lambda: "ollama")
    monkeypatch.setattr(diagnostics, "ollama_settings", lambda **kw: ("http://localhost:11434", "qwen3:4b"))
    monkeypatch.setattr(diagnostics, "translation_profile", lambda: "fixture")
    monkeypatch.setattr(diagnostics, "_module_available", lambda name: True)
    monkeypatch.setattr(diagnostics, "runtime_details", lambda: {"supported": True})
    monkeypatch.setattr(diagnostics, "local_ollama_json", lambda *_a, **_kw: {"models": [{"name": "qwen3:4b"}]})
    monkeypatch.setenv("HF_TOKEN", "fixture-secret-not-for-display")
    return root


def _populate(root):
    root.mkdir()
    for name in FILES:
        (root / name).write_bytes(b"nonempty fixture, not model weights")


def _assert_private(result):
    assert "private-cache-location" not in json.dumps(result)
    assert "fixture-secret-not-for-display" not in json.dumps(result)
    assert not result["speakers"]["inference_verified"]
    assert result["speakers"]["dependencies_available"]
    assert result["ollama"]["available"]


def _assert_damaged(result):
    _assert_private(result)
    assert not result["speakers_configured"]
    assert not result["speakers"]["model_cache_files_present"]
    assert "LINKSCRIBE_SPEAKER_CACHE" in result["speakers"]["error"]
    assert result["speakers"]["error"] in result["warnings"]
    assert not any("pinned public model will download" in warning for warning in result["warnings"])


@pytest.mark.parametrize("name", FILES)
@pytest.mark.parametrize("shape", ["empty", "directory", "dangling_symlink"])
def test_damaged_required_entry_is_not_a_ready_or_first_use_cache(cache, name, shape):
    _populate(cache)
    path = cache / name
    path.unlink()
    if shape == "empty":
        path.touch()
    elif shape == "directory":
        path.mkdir()
    else:
        try:
            path.symlink_to(cache / "missing-target")
        except (OSError, NotImplementedError):
            pytest.skip("File symlinks unavailable")
    before = path.lstat()
    _assert_damaged(diagnostics.report())
    assert path.lstat() == before
    assert not (cache / "missing-target").exists()
    assert all((cache / other).read_bytes() == b"nonempty fixture, not model weights"
               for other in FILES if other != name)


def test_missing_first_entry_does_not_hide_later_invalid_entry(cache):
    _populate(cache)
    (cache / FILES[0]).unlink()
    (cache / FILES[-1]).write_bytes(b"")
    _assert_damaged(diagnostics.report())
    assert not (cache / FILES[0]).exists()
    assert (cache / FILES[-1]).read_bytes() == b""


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="POSIX FIFO required")
def test_special_file_is_not_a_cached_model(cache):
    _populate(cache)
    path = cache / FILES[1]
    path.unlink()
    os.mkfifo(path)
    before = path.lstat()
    _assert_damaged(diagnostics.report())
    assert path.lstat() == before


@pytest.mark.parametrize("shape", ["absent", "partial", "complete", "symlink"])
def test_normal_cache_states_remain_read_only(cache, shape):
    if shape != "absent":
        _populate(cache)
    if shape == "partial":
        (cache / FILES[0]).unlink()
    elif shape == "symlink":
        target = cache / "local-target"
        path = cache / FILES[0]
        path.rename(target)
        try:
            path.symlink_to(target)
        except (OSError, NotImplementedError):
            pytest.skip("File symlinks unavailable")
    before = sorted(cache.iterdir()) if cache.exists() else []
    result = diagnostics.report()
    _assert_private(result)
    assert result["speakers_configured"]
    assert "error" not in result["speakers"]
    complete = shape in {"complete", "symlink"}
    assert result["speakers"]["model_cache_files_present"] is complete
    assert any("pinned public model will download" in warning for warning in result["warnings"]) is not complete
    assert (sorted(cache.iterdir()) if cache.exists() else []) == before
    assert cache.exists() is (shape != "absent")
