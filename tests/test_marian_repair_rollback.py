"""Failed replacement/rollback must not discard the existing model cache."""
import errno
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace

import pytest

import marian_translation as mt


@pytest.fixture
def prepared(tmp_path, monkeypatch):
    for pair in ("en-el", "el-en"):
        directory = tmp_path / pair
        directory.mkdir()
        (directory / "model.bin").write_bytes(pair.encode())
    monkeypatch.setattr(mt, "cache_root", lambda: tmp_path)
    monkeypatch.setattr(mt.shutil, "disk_usage", lambda _: SimpleNamespace(free=3_000_000_000))
    monkeypatch.setattr(mt, "_download_archive", lambda *_: None)

    def extract(_, directory):
        for name in ("source.spm", "target.spm", "LICENSE", "README.md"):
            (directory / name).write_bytes(name.encode())

    class Converter:
        def __init__(self, *_):
            pass

        def convert(self, directory, **_):
            path = Path(directory)
            path.mkdir()
            for name in ("model.bin", "config.json", "shared_vocabulary.json"):
                (path / name).write_bytes(b"replacement")

    converters = ModuleType("ctranslate2.converters")
    converters.MarianConverter = Converter
    package = ModuleType("ctranslate2")
    package.converters = converters
    monkeypatch.setitem(sys.modules, "ctranslate2", package)
    monkeypatch.setitem(sys.modules, "ctranslate2.converters", converters)
    monkeypatch.setitem(sys.modules, "sentencepiece", ModuleType("sentencepiece"))
    monkeypatch.setattr(mt, "_extract_model", extract)
    monkeypatch.setattr(mt.importlib.metadata, "version", lambda _: "test")
    monkeypatch.setattr(mt, "_load_model", SimpleNamespace(cache_clear=lambda: None))
    return tmp_path


@pytest.mark.parametrize("failure", ["initial", "install", "rollback", "none"])
def test_repair_preserves_previous_model(prepared, monkeypatch, failure):
    root = prepared
    directory = root / "en-el"
    original_rename = Path.rename

    def rename(path, target):
        if failure == "initial" and path == directory:
            raise OSError(errno.EACCES, "move old cache failed")
        if failure in {"install", "rollback"} and path.name == "converted":
            raise OSError(errno.EACCES, "install failed")
        if failure == "rollback" and path.name == "previous":
            raise OSError(errno.EACCES, "restore failed")
        return original_rename(path, target)

    monkeypatch.setattr(Path, "rename", rename)
    if failure == "none":
        assert mt.prepare_model("en-el", repair=True) == directory
        assert (directory / "model.bin").read_bytes() == b"replacement"
    else:
        with pytest.raises(mt.TranslationError) as error:
            mt.prepare_model("en-el", repair=True)
        if failure == "rollback":
            backups = list(root.glob(".repair-en-el-*/previous"))
            assert len(backups) == 1
            assert (backups[0] / "model.bin").read_bytes() == b"en-el"
            assert str(backups[0]) in str(error.value)
            assert not directory.exists()
        else:
            assert (directory / "model.bin").read_bytes() == b"en-el"
    assert (root / "el-en" / "model.bin").read_bytes() == b"el-en"
    assert not list(root.glob(".prepare-*"))
    if failure != "rollback":
        assert sorted(path.name for path in root.iterdir()) == [".setup.lock", "el-en", "en-el"]
