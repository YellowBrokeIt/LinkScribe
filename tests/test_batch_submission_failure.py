"""A failed batch reservation must not leak queue slots or job directories."""
import sqlite3
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

import app

URLS = "https://www.youtube.com/watch?v=dQw4w9WgXcQ\nhttps://www.youtube.com/watch?v=abcdefghijk"


@pytest.mark.parametrize("failure", ["parent_directory", "second_child", "sqlite", "executor", "journal_validation"])
def test_failed_batch_submission_rolls_back_reservation(monkeypatch, tmp_path, failure):
    monkeypatch.setattr(app, "DATA_DIR", tmp_path)
    monkeypatch.setattr(app, "jobs", {})
    monkeypatch.setattr(app, "batches", {})
    # An unrelated active upload must be left alone.
    unrelated = app._new_job("uploaded:existing.wav")
    sentinel = unrelated.workdir / "owned.txt"
    sentinel.write_text("preserve")
    original_mkdir = Path.mkdir
    original_new = app._new_job
    calls = []
    journal = []
    marked = []
    scheduled = []

    def mkdir(path, *args, **kwargs):
        if failure == "parent_directory" and path.parent == tmp_path / "batches":
            raise OSError("owned directory failure")
        return original_mkdir(path, *args, **kwargs)

    def new(*args, **kwargs):
        calls.append(args)
        if failure == "second_child" and len(calls) == 2:
            raise OSError("owned child directory failure")
        return original_new(*args, **kwargs)

    def create(identifier, items, options):
        if failure == "sqlite":
            # Exercise a real SQLite failure at the durable journal boundary.
            sqlite3.connect(str(tmp_path / "missing" / "journal.sqlite3"))
        if failure == "journal_validation":
            raise ValueError(app.batch_store.UNREADABLE_OPTIONS)
        journal.append((identifier, items, options))

    def submit(*args):
        if failure == "executor":
            raise RuntimeError("owned executor shutdown")
        scheduled.append(args)

    monkeypatch.setattr(Path, "mkdir", mkdir)
    monkeypatch.setattr(app, "_new_job", new)
    monkeypatch.setattr(app.batch_store, "create", create)
    monkeypatch.setattr(app.batch_store, "mark_batch", lambda *args: marked.append(args))
    monkeypatch.setattr(app, "pool", SimpleNamespace(submit=submit))
    request = SimpleNamespace(headers={})
    with pytest.raises(HTTPException) as caught:
        app.submit_batch(request, URLS, "smart", "auto", "small", True, False, "none", False, False)
    assert caught.value.status_code == 503
    assert set(app.jobs) == {unrelated.id}
    assert app.batches == {}
    assert app._active_count() == 1
    assert sentinel.read_text() == "preserve"
    assert not scheduled
    assert set(tmp_path.iterdir()) <= {unrelated.workdir, tmp_path / "batches"}
    if (tmp_path / "batches").exists():
        assert not list((tmp_path / "batches").iterdir())
    assert len(journal) == (failure == "executor")
    assert marked == ([(journal[0][0], "error")] if journal else [])
    # Recovery of the failed resource must allow a new batch immediately.
    failure = None
    accepted = app.submit_batch(request, URLS, "smart", "auto", "small", True, False, "none", False, False)
    assert accepted["count"] == 2
    assert len(scheduled) == 1
    assert app._active_count() == 2
    assert len(app.batches[accepted["id"]].job_ids) == 2
    assert sentinel.read_text() == "preserve"
