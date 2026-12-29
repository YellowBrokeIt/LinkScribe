import zipfile
from pathlib import Path
import pytest
from recover_candidate_tree import blob_id, inventory, recover


def entry(path, data, mode="100644"):
    return dict(path=path, type="blob", mode=mode, sha=blob_id(data), size=len(data))


def tree(*entries):
    return {"truncated": False, "tree": list(entries)}


def test_exact_overlay_and_deleted_files(tmp_path):
    z = tmp_path / "old.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("LinkScribe/app.py", b"old")
        f.writestr("LinkScribe/static/index.html", b"same")
        f.writestr("LinkScribe/deleted.py", b"deleted")
    manifest = tree(entry("app.py", b"new", "100755"), entry("static/index.html", b"same"))
    overlay = tmp_path / "overlay"
    overlay.mkdir()
    (overlay / "app.py").write_bytes(b"new")
    dest = tmp_path / "new"
    result = recover(z, manifest, overlay, dest, "runtime")
    assert result["complete"] and result["overlay_matches"] == ["app.py"]
    assert (dest / "app.py").read_bytes() == b"new"
    assert (dest / "app.py").stat().st_mode & 0o777 == 0o755
    assert not (dest / "deleted.py").exists()
    with pytest.raises(FileExistsError):
        recover(z, manifest, overlay, dest, "runtime")


def test_missing_or_wrong_bytes_never_publish(tmp_path):
    z = tmp_path / "old.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("LinkScribe/app.py", b"bad")
    overlay = tmp_path / "overlay"
    overlay.mkdir()
    (overlay / "app.py").write_bytes(b"bad")
    dest = tmp_path / "dest"
    result = recover(z, tree(entry("app.py", b"new")), overlay, dest, "runtime")
    assert not result["complete"] and not dest.exists()
    assert result["missing"][0]["path"] == "app.py"


@pytest.mark.parametrize("path", ["../escape", "/absolute", "a/../b", "a\\b", "a:b", ".git/config", "a//b"])
def test_unsafe_inventory(path):
    with pytest.raises(ValueError):
        inventory(tree(entry(path, b"x")), "all")


def test_truncated_and_duplicate_inventory():
    with pytest.raises(ValueError):
        inventory({"truncated": True, "tree": []}, "all")
    e = entry("app.py", b"x")
    with pytest.raises(ValueError):
        inventory(tree(e, e), "all")


def test_overlay_symlink_rejected(tmp_path):
    z = tmp_path / "old.zip"
    with zipfile.ZipFile(z, "w"):
        pass
    real = tmp_path / "real"
    real.mkdir()
    (real / "app.py").write_bytes(b"new")
    overlay = tmp_path / "overlay"
    overlay.symlink_to(real, target_is_directory=True)
    assert not recover(z, tree(entry("app.py", b"new")), overlay, None)["complete"]


def test_duplicate_archive_member(tmp_path):
    z = tmp_path / "old.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("LinkScribe/app.py", b"x")
        with pytest.warns(UserWarning):
            f.writestr("LinkScribe/app.py", b"x")
    with pytest.raises(ValueError):
        recover(z, tree(entry("app.py", b"x")), None, None)
