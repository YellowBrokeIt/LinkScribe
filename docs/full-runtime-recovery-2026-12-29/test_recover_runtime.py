import copy
import hashlib
import zipfile

import pytest
import recover_runtime as rr


@pytest.fixture
def example(tmp_path, monkeypatch):
    archive = tmp_path / "source.zip"
    old = b"alpha\nbeta\n"
    new = "alpha\nΕλληνικά\n".encode()
    same = b"#!/bin/sh\n"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("LinkScribe/static/index.html", old)
        z.writestr("LinkScribe/launch.sh", same)
    monkeypatch.setattr(rr, "ARCHIVE_SHA256", hashlib.sha256(archive.read_bytes()).hexdigest())
    def item(name, data, mode):
        return dict(path=name, sha=rr.blob(data), size=len(data), mode=mode, type="blob")
    inventory = {"truncated": False, "tree": [item("static/index.html", new, "100644"),
                                              item("launch.sh", same, "100755")]}
    manifest = [["static/index.html", rr.blob(old), rr.blob(new), [[1, 1, ["Ελληνικά"]]]]]
    return archive, inventory, manifest, new, same


def test_nested_recovery_and_executable(example, tmp_path):
    archive, inventory, manifest, new, same = example
    result = rr.reconstruct(archive, inventory, manifest)
    destination = tmp_path / "runtime"
    rr.write_runtime(result, destination)
    assert (destination / "static/index.html").read_bytes() == new
    assert (destination / "launch.sh").read_bytes() == same
    assert (destination / "launch.sh").stat().st_mode & 0o111
    with pytest.raises(FileExistsError):
        rr.write_runtime(result, destination)
    assert (destination / "static/index.html").read_bytes() == new


@pytest.mark.parametrize("defect", ["base", "target", "missing", "extra", "duplicate", "interval", "negative", "bool", "newline", "content", "size", "truncated", "path", "mode", "archive"])
def test_refuses_unverified_recovery(example, defect):
    archive, inventory, manifest, _, _ = example
    inventory, manifest = copy.deepcopy(inventory), copy.deepcopy(manifest)
    if defect == "base": manifest[0][1] = "0" * 40
    elif defect == "target": manifest[0][2] = "0" * 40
    elif defect == "missing": manifest.clear()
    elif defect == "extra": manifest[0][0] = "unknown.txt"
    elif defect == "duplicate": manifest.append(copy.deepcopy(manifest[0]))
    elif defect == "interval": manifest[0][3][0][0] = 100
    elif defect == "negative": manifest[0][3][0][1] = -1
    elif defect == "bool": manifest[0][3][0][0] = True
    elif defect == "newline": manifest[0][3][0][2] = ["bad\nline"]
    elif defect == "content": manifest[0][3][0][2] = ["wrong"]
    elif defect == "size": inventory["tree"][0]["size"] += 1
    elif defect == "truncated": inventory["truncated"] = True
    elif defect == "path": inventory["tree"][0]["path"] = "../escape"
    elif defect == "mode": inventory["tree"][0]["mode"] = "120000"
    elif defect == "archive": archive.write_bytes(b"not archive")
    with pytest.raises(ValueError):
        rr.reconstruct(archive, inventory, manifest)


@pytest.mark.parametrize("name", ["a/../b", "a//b", "a\\b", "C:x", "/etc/passwd", ".git/config", "a/.GIT/config", ".", ""])
def test_rejects_unsafe_paths(name):
    with pytest.raises(ValueError):
        rr.safe_path(name)


def test_symlink_parent_refused(example, tmp_path):
    archive, inventory, manifest, _, _ = example
    result = rr.reconstruct(archive, inventory, manifest)
    real = tmp_path / "real"
    real.mkdir()
    link = tmp_path / "alias"
    link.symlink_to(real, target_is_directory=True)
    with pytest.raises(ValueError, match="Symlinked"):
        rr.write_runtime(result, link / "new")
    assert not list(real.iterdir())
