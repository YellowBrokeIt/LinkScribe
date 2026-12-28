"""Read-only setup diagnostics must distinguish impossible cache roots."""
import json

import pytest

import diagnostics


@pytest.fixture(autouse=True)
def configured(monkeypatch, tmp_path):
    monkeypatch.setenv("LINKSCRIBE_TRANSLATION_BACKEND", "marian")
    monkeypatch.setenv("LINKSCRIBE_SPEAKER_BACKEND", "speechbrain")
    monkeypatch.setenv("LINKSCRIBE_TRANSLATION_CACHE", str(tmp_path / "translator"))
    monkeypatch.setenv("LINKSCRIBE_SPEAKER_CACHE", str(tmp_path / "speakers"))
    monkeypatch.setattr(diagnostics, "_module_available", lambda name: True)
    monkeypatch.setattr(diagnostics, "runtime_details", lambda: {"supported": True})
    monkeypatch.setattr(diagnostics, "local_ollama_json", lambda *_a, **_kw: {"models": []})


@pytest.mark.parametrize("kind,setting", [
    ("translation", "LINKSCRIBE_TRANSLATION_CACHE"),
    ("speakers", "LINKSCRIBE_SPEAKER_CACHE"),
])
@pytest.mark.parametrize("shape", ["file", "below_file", "dangling_symlink", "below_dangling_symlink"])
def test_impossible_cache_roots_are_not_reported_as_first_use(kind, setting, shape, monkeypatch, tmp_path):
    blocked = tmp_path / "private-cache-location"
    if "symlink" in shape:
        try:
            blocked.symlink_to(tmp_path / "absent-target", target_is_directory=True)
        except (OSError, NotImplementedError):
            pytest.skip("Directory symlinks are unavailable")
    else:
        blocked.write_bytes(b"must not be overwritten")
    path = blocked / "nested" if shape.startswith("below_") else blocked
    monkeypatch.setenv(setting, str(path))
    result = diagnostics.report()
    assert setting in result[kind]["error"]
    assert result[kind]["dependencies_available"] is True
    assert any(setting in warning for warning in result["warnings"])
    if kind == "speakers":
        assert not result["speakers_configured"]
        assert not result["speakers"]["model_cache_files_present"]
    else:
        assert "pairs_cached" not in result["translation"]
    assert "private-cache-location" not in json.dumps(result)
    assert not (tmp_path / "absent-target").exists()
    if not blocked.is_symlink():
        assert blocked.read_bytes() == b"must not be overwritten"


@pytest.mark.parametrize("shape", ["missing", "directory", "symlink"])
def test_ordinary_cache_roots_remain_read_only(shape, monkeypatch, tmp_path):
    root = tmp_path / "root"
    if shape == "directory":
        root.mkdir()
    elif shape == "symlink":
        target = tmp_path / "target"
        target.mkdir()
        try:
            root.symlink_to(target, target_is_directory=True)
        except (OSError, NotImplementedError):
            pytest.skip("Directory symlinks are unavailable")
    for key in ("LINKSCRIBE_TRANSLATION_CACHE", "LINKSCRIBE_SPEAKER_CACHE"):
        monkeypatch.setenv(key, str(root / "missing" / "nested"))
    result = diagnostics.report()
    assert "error" not in result["translation"]
    assert "error" not in result["speakers"]
    assert result["translation"]["pairs_cached"] == {"en-el": False, "el-en": False}
    assert result["speakers_configured"] is True
    assert not result["speakers"]["model_cache_files_present"]
    assert any("download" in warning for warning in result["warnings"])
    assert not (root / "missing").exists()
    if shape == "missing":
        assert not root.exists()
