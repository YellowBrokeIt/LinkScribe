"""Deleted or identity-uncertain batch items must not become retry proposals."""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app
import batch_store
import library

BATCH = "a" * 32
ID = "b" * 32
OTHER = "c" * 32
URL = "https://vimeo.com/12345678"
OTHER_URL = "https://vimeo.com/12345679"
FAILURE = "Provider returned no downloadable video formats."
OPTIONS = dict(mode="audio", language="auto", model="small", speakers=False,
               target="none", summary=False, highlights=False)


@pytest.mark.parametrize("kind,prior,expected_error,expected_stage,retry", [
    ("matching", "done", batch_store.REMOVED_ERROR, "Transcript removed from library", False),
    ("mismatch", "done", batch_store.SOURCE_MISMATCH_ERROR, "Saved source mismatch", False),
    ("unreadable", "done", batch_store.UNVERIFIED_REMOVAL_ERROR, "Saved source identity unverified", False),
    ("mismatch", "working", batch_store.SOURCE_MISMATCH_ERROR, "Saved source mismatch", False),
    ("unreadable", "working", batch_store.UNVERIFIED_REMOVAL_ERROR, "Saved source identity unverified", False),
    ("mismatch", "error", FAILURE, "Restored from disk", True),
    ("unreadable", "error", FAILURE, "Restored from disk", True),
])
def test_delete_retry_projection(tmp_path, monkeypatch, kind, prior, expected_error, expected_stage, retry):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    monkeypatch.setattr(app, "DATA_DIR", tmp_path / "jobs")
    monkeypatch.setattr(app, "jobs", {})
    monkeypatch.setattr(app, "batches", {})
    calls = []
    monkeypatch.setattr(app.pool, "submit", lambda *a: calls.append(a))
    batch_store.create(BATCH, [dict(id=ID, source=URL, title="Original"),
                               dict(id=OTHER, source=OTHER_URL, title="Sibling")], OPTIONS)
    library.save(ID, URL, "Original", "el", "local_audio_ai",
                 [{"start": 0., "end": 1., "text": "Ελληνικά."}])
    batch_store.mark_item(ID, prior, error=FAILURE if prior == "error" else "",
                          library_id=ID if prior == "done" else "")
    batch_store.mark_item(OTHER, "error", error=FAILURE)
    batch_store.mark_batch(BATCH, "done")
    if kind != "matching":
        with library._transaction() as db:
            value = OTHER_URL if kind == "mismatch" else b"not native text"
            db.execute("UPDATE transcripts SET source=? WHERE id=?", (value, ID))
    # The deletion endpoint still has a cached job; it may report generic
    # removal even when the durable journal preserves a different receipt.
    app.jobs[ID] = app.Job(ID, Path(app.DATA_DIR) / ID, URL, status=prior,
                           batch_id=BATCH, library_id=ID if prior == "done" else "")
    client = TestClient(app.app)
    response = client.delete(f"/api/library/{ID}")
    assert response.status_code == 200 and response.json()["ok"] is True
    assert library.get(ID) is None
    for restart in (False, True):
        if restart:
            app.jobs.clear(); app.batches.clear()
        before = batch_store.get(BATCH)
        detail = client.get(f"/api/batches/{BATCH}").json()
        assert detail["failed_sources"] == ([URL, OTHER_URL] if retry else [OTHER_URL])
        assert detail["jobs"][0]["error"] == expected_error
        assert detail["jobs"][0]["stage"] == expected_stage
        assert detail["jobs"][0]["library_id"] == ""
        assert detail["jobs"][1]["error"] == FAILURE
        assert batch_store.get(BATCH) == before
    assert calls == []
