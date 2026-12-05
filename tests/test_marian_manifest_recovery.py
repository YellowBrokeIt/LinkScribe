"""Damaged optional model caches must not crash setup diagnostics."""
import hashlib
import json

import pytest

import marian_translation as mt


@pytest.fixture
def caches(tmp_path, monkeypatch):
    monkeypatch.setenv("LINKSCRIBE_TRANSLATION_CACHE", str(tmp_path))
    manifests = {}
    for pair in mt.MODEL_SPECS:
        directory = tmp_path / pair
        directory.mkdir()
        manifest = {"format": "linkscribe-marian-v1", "pair": pair,
                    "source": mt.MODEL_SPECS[pair], "quantization": "int8", "files": {}}
        for name in mt.RUNTIME_FILES:
            data = b"x"
            (directory / name).write_bytes(data)
            manifest["files"][name] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        (directory / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        manifests[pair] = manifest
    return tmp_path, manifests


@pytest.mark.parametrize("damage", ["array", "missing-digest", "bad-digest", "bool-size",
                                    "float-size", "duplicate", "deep"])
def test_invalid_cache_is_reported_as_missing_and_repairable(caches, damage):
    root, manifests = caches
    manifest = manifests["en-el"]
    path = root / "en-el" / "manifest.json"
    if damage == "array":
        manifest["files"] = sorted(mt.RUNTIME_FILES)
    elif damage == "missing-digest":
        del manifest["files"]["model.bin"]["sha256"]
    elif damage == "bad-digest":
        manifest["files"]["model.bin"]["sha256"] = "not-a-checksum"
    elif damage == "bool-size":
        manifest["files"]["model.bin"]["bytes"] = True
    elif damage == "float-size":
        manifest["files"]["model.bin"]["bytes"] = 1.0
    raw = json.dumps(manifest)
    if damage == "duplicate":
        raw = raw.replace('"pair": "en-el"', '"pair": "el-en", "pair": "en-el"', 1)
    elif damage == "deep":
        raw = '{"nested":' + '[' * 10000 + '0' + ']' * 10000 + '}'
    path.write_text(raw, encoding="utf-8")
    for verify in (False, True):
        with pytest.raises(mt.TranslationError, match="--pair en-el --repair"):
            mt._read_manifest(root / "en-el", "en-el", verify_files=verify)
    assert mt.cache_status()["pairs_cached"] == {"en-el": False, "el-en": True}
    assert path.read_text(encoding="utf-8") == raw


def test_status_stays_lightweight_and_full_validation_still_hashes(caches, monkeypatch):
    root, _ = caches
    (root / "en-el" / "model.bin").write_bytes(b"y")
    with pytest.raises(mt.TranslationError, match="damaged"):
        mt._read_manifest(root / "en-el", "en-el", verify_files=True)
    assert mt._read_manifest(root / "el-en", "el-en", verify_files=True)["pair"] == "el-en"
    monkeypatch.setattr(mt, "_sha256", lambda path: pytest.fail("diagnostics hashed model weights"))
    assert mt.cache_status()["pairs_cached"] == {"en-el": True, "el-en": True}
