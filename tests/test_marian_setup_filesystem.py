"""Model setup failures before downloading must preserve local data."""
import errno
from types import SimpleNamespace
import sys
import types

import pytest

import marian_translation as mt


@pytest.fixture
def no_download(monkeypatch):
    # These cases stop before model preparation; no ML packages or network needed.
    converters = types.ModuleType("ctranslate2.converters")
    converters.MarianConverter = object
    package = types.ModuleType("ctranslate2")
    package.converters = converters
    monkeypatch.setitem(sys.modules, "ctranslate2", package)
    monkeypatch.setitem(sys.modules, "ctranslate2.converters", converters)
    monkeypatch.setitem(sys.modules, "sentencepiece", types.ModuleType("sentencepiece"))
    monkeypatch.setattr(mt, "_download_archive", lambda *_: pytest.fail("unexpected download"))


def test_cache_root_is_existing_file(tmp_path, monkeypatch, no_download):
    root = tmp_path / "cache"
    root.write_bytes(b"keep this file")
    monkeypatch.setattr(mt, "cache_root", lambda: root)
    with pytest.raises(mt.TranslationError, match="could not be prepared") as failure:
        mt.prepare_model("en-el")
    assert isinstance(failure.value.__cause__, OSError)
    assert root.read_bytes() == b"keep this file"


def test_disk_usage_failure_does_not_damage_existing_pair(tmp_path, monkeypatch, no_download):
    monkeypatch.setattr(mt, "cache_root", lambda: tmp_path)
    for pair in ("en-el", "el-en"):
        (tmp_path / pair).mkdir()
        (tmp_path / pair / "model.bin").write_bytes(pair.encode())

    def fail(_):
        raise OSError(errno.EIO, "disk usage unavailable")

    monkeypatch.setattr(mt.shutil, "disk_usage", fail)
    with pytest.raises(mt.TranslationError, match="could not be prepared") as failure:
        mt.prepare_model("en-el", repair=True)
    assert failure.value.__cause__.errno == errno.EIO
    for pair in ("en-el", "el-en"):
        assert (tmp_path / pair / "model.bin").read_bytes() == pair.encode()
    assert sorted(path.name for path in tmp_path.iterdir()) == [".setup.lock", "el-en", "en-el"]


def test_low_disk_space_preserves_specific_error(tmp_path, monkeypatch, no_download):
    monkeypatch.setattr(mt, "cache_root", lambda: tmp_path)
    monkeypatch.setattr(mt.shutil, "disk_usage", lambda _: SimpleNamespace(free=10))
    with pytest.raises(mt.TranslationError, match="2.2 GB") as failure:
        mt.prepare_model("en-el")
    assert failure.value.__cause__ is None
    assert sorted(path.name for path in tmp_path.iterdir()) == [".setup.lock"]


def test_valid_existing_cache_needs_no_disk_probe(tmp_path, monkeypatch, no_download):
    directory = tmp_path / "en-el"
    directory.mkdir()
    monkeypatch.setattr(mt, "cache_root", lambda: tmp_path)
    validated = []
    monkeypatch.setattr(mt, "_read_manifest", lambda path, pair, **kw: validated.append((path, pair, kw)))
    monkeypatch.setattr(mt.shutil, "disk_usage", lambda _: pytest.fail("unexpected disk probe"))
    assert mt.prepare_model("en-el") == directory
    assert validated == [(directory, "en-el", {"verify_files": True})]
