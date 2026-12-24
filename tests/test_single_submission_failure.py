"""Standalone submissions must release owned resources after storage failures."""
import io
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException, UploadFile

import app


class FaultySpool(io.BytesIO):
    def __init__(self, failure):
        super().__init__(b"recording")
        self.failure = failure

    def seek(self, *args):
        if self.failure == "seek":
            raise OSError("spool seek failed")
        return super().seek(*args)

    def read(self, *args):
        if self.failure == "read":
            raise OSError("spool read failed")
        return super().read(*args)

    def close(self):
        super().close()
        if self.failure == "close":
            self.failure = None
            raise OSError("spool close failed")


@pytest.mark.parametrize("failure", ["seek", "read", "close", "directory", "write", "link_directory"])
def test_standalone_storage_failure(monkeypatch, tmp_path, failure):
    monkeypatch.setattr(app, "DATA_DIR", tmp_path)
    monkeypatch.setattr(app, "jobs", {})
    monkeypatch.setattr(app, "batches", {})
    unrelated = app._new_job("uploaded:existing.wav")
    sentinel = unrelated.workdir / "keep.txt"
    sentinel.write_text("keep")
    scheduled = []
    monkeypatch.setattr(app, "pool", SimpleNamespace(submit=lambda *args: scheduled.append(args)))
    original_mkdir = Path.mkdir
    original_open = Path.open

    def mkdir(path, *args, **kwargs):
        if failure in {"directory", "link_directory"} and path.parent == tmp_path:
            raise OSError("storage unavailable")
        return original_mkdir(path, *args, **kwargs)

    def open_file(path, *args, **kwargs):
        if failure == "write" and path.name == "input.wav":
            raise OSError("destination unavailable")
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, "mkdir", mkdir)
    monkeypatch.setattr(Path, "open", open_file)
    request = SimpleNamespace(headers={})
    spool = FaultySpool(failure)
    upload = UploadFile(file=spool, filename="δοκιμή.wav")
    with pytest.raises(HTTPException) as caught:
        if failure == "link_directory":
            app.submit_link(request, "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "smart", "auto", "small", True, False, "none", False, False)
        else:
            app.submit_upload(request, upload, "auto", "small", True, False, "none", False, False)
    assert caught.value.status_code == 503
    if failure != "link_directory":
        assert spool.closed
    assert not scheduled
    assert set(app.jobs) == {unrelated.id}
    assert app._active_count() == 1
    assert set(tmp_path.iterdir()) == {unrelated.workdir}
    assert sentinel.read_text() == "keep"
    failure = None
    retry = UploadFile(file=io.BytesIO(b"recording"), filename="δοκιμή.wav")
    result = app.submit_upload(request, retry, "auto", "small", True, False, "none", False, False)
    assert retry.file.closed
    assert len(scheduled) == 1
    assert app._active_count() == 2
    assert (app.jobs[result["id"]].workdir / "input.wav").read_bytes() == b"recording"


def test_upload_validation_still_releases_spool(monkeypatch, tmp_path):
    monkeypatch.setattr(app, "DATA_DIR", tmp_path)
    monkeypatch.setattr(app, "jobs", {})
    monkeypatch.setattr(app, "batches", {})
    upload = UploadFile(file=io.BytesIO(), filename="test.wav")
    with pytest.raises(HTTPException) as caught:
        app.submit_upload(SimpleNamespace(headers={}), upload, "auto", "small", True, False, "none", False, False)
    assert caught.value.status_code == 400
    assert upload.file.closed
    assert not app.jobs
    assert not list(tmp_path.iterdir())
