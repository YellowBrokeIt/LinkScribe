"""Recover a verified old cache after a process dies in the replacement gap."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest
import marian_translation as mt


def make_cache(directory, pair="en-el"):
    directory.mkdir(parents=True)
    files = {}
    for name in mt.RUNTIME_FILES:
        data = (pair + name).encode()
        (directory / name).write_bytes(data)
        files[name] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    (directory / "manifest.json").write_text(json.dumps({
        "format": "linkscribe-marian-v1", "pair": pair,
        "source": mt.MODEL_SPECS[pair], "quantization": "int8", "files": files,
    }), encoding="utf-8")


@pytest.fixture(autouse=True)
def no_download(tmp_path, monkeypatch):
    monkeypatch.setenv("LINKSCRIBE_TRANSLATION_CACHE", str(tmp_path))
    monkeypatch.setitem(sys.modules, "ctranslate2.converters", None)


def test_prepare_recovers_after_process_exit(tmp_path):
    directory = tmp_path / "en-el"
    make_cache(directory)
    make_cache(tmp_path / "el-en", "el-en")
    # Use a separate process and the real setup lock; terminate without
    # running cleanup at precisely the old-cache rename boundary.
    code = """
import os
from pathlib import Path
import marian_translation as mt
root = mt.cache_root()
with mt._cache_setup_lock(root):
    backup = root / '.repair-en-el-crashed'
    backup.mkdir()
    (root / 'en-el').rename(backup / 'previous')
    os._exit(23)
"""
    env = dict(os.environ)
    env["PYTHONPATH"] = str(Path(mt.__file__).resolve().parent) + os.pathsep + env.get("PYTHONPATH", "")
    child = subprocess.run([sys.executable, "-c", code], env=env, timeout=15)
    assert child.returncode == 23
    assert not directory.exists()
    assert mt.prepare_model("en-el") == directory
    assert (directory / "model.bin").read_bytes() == b"en-elmodel.bin"
    assert (tmp_path / "el-en" / "model.bin").read_bytes() == b"el-enmodel.bin"
    assert not (tmp_path / ".repair-en-el-crashed").exists()


def test_recovery_ignores_damaged_and_other_pair(tmp_path):
    valid = tmp_path / ".repair-en-el-valid" / "previous"
    damaged = tmp_path / ".repair-en-el-damaged" / "previous"
    other = tmp_path / ".repair-el-en-other" / "previous"
    make_cache(valid)
    make_cache(damaged)
    make_cache(other, "el-en")
    # Same size, wrong digest: size-only validation would accept it.
    path = damaged / "model.bin"
    path.write_bytes(b"x" * path.stat().st_size)
    mt.prepare_model("en-el")
    assert (tmp_path / "en-el" / "model.bin").read_bytes() == b"en-elmodel.bin"
    assert damaged.exists() and other.exists()


def test_recovery_refuses_ambiguous_previous_caches(tmp_path):
    for suffix in ("one", "two"):
        make_cache(tmp_path / f".repair-en-el-{suffix}" / "previous")
    with pytest.raises(mt.TranslationError, match="Multiple verified"):
        mt.prepare_model("en-el")
    assert not (tmp_path / "en-el").exists()
    assert len(list(tmp_path.glob(".repair-en-el-*/previous"))) == 2


def test_existing_cache_is_never_replaced(tmp_path):
    directory = tmp_path / "en-el"
    make_cache(directory)
    previous = tmp_path / ".repair-en-el-old" / "previous"
    make_cache(previous)
    (directory / "model.bin").write_bytes(b"current")
    with pytest.raises(mt.TranslationError, match="incomplete or damaged"):
        mt.prepare_model("en-el")
    assert (directory / "model.bin").read_bytes() == b"current"
    assert previous.exists()


def test_model_load_recovers_gap_after_initial_exists_check(tmp_path, monkeypatch):
    directory = tmp_path / "en-el"
    make_cache(directory)
    original_lock = mt._cache_setup_lock

    @contextmanager
    def interrupted(root):
        backup = root / ".repair-en-el-interrupted"
        backup.mkdir()
        directory.rename(backup / "previous")
        with original_lock(root):
            yield

    monkeypatch.setattr(mt, "_cache_setup_lock", interrupted)
    monkeypatch.setitem(sys.modules, "ctranslate2", SimpleNamespace(
        Translator=lambda path, **_: (Path(path) / "model.bin").read_bytes()))
    monkeypatch.setitem(sys.modules, "sentencepiece", SimpleNamespace(
        SentencePieceProcessor=lambda model_file: Path(model_file).read_bytes()))
    mt._load_model.cache_clear()
    try:
        assert mt._load_model("en-el", str(tmp_path), 1) == (
            b"en-elmodel.bin", b"en-elsource.spm", b"en-eltarget.spm")
    finally:
        mt._load_model.cache_clear()


def test_failed_restore_preserves_previous(tmp_path, monkeypatch):
    previous = tmp_path / ".repair-en-el-old" / "previous"
    make_cache(previous)
    original_rename = Path.rename

    def rename(path, target):
        if path == previous:
            raise PermissionError("restore blocked")
        return original_rename(path, target)

    monkeypatch.setattr(Path, "rename", rename)
    with pytest.raises(mt.TranslationError, match="Could not restore"):
        mt.prepare_model("en-el")
    assert (previous / "model.bin").read_bytes() == b"en-elmodel.bin"
    assert not (tmp_path / "en-el").exists()
