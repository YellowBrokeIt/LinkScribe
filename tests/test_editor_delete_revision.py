"""A delete selected in the editor must not remove a newer saved revision."""
import hashlib
import sqlite3

import pytest
from fastapi.testclient import TestClient

import app
import batch_store
import library

ID = "a" * 32
BATCH = "b" * 32
SOURCE = "https://vimeo.com/1"
FINGERPRINT = hashlib.sha256(SOURCE.encode()).hexdigest()


@pytest.fixture
def saved(monkeypatch, tmp_path):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    monkeypatch.setattr(app, "DATA_DIR", tmp_path / "jobs")
    monkeypatch.setattr(app, "jobs", {})
    monkeypatch.setattr(app, "batches", {})
    batch_store.create(BATCH, [{"id": ID, "source": SOURCE, "title": "Original"}], {})
    library.save(ID, SOURCE, "Original", "el", "captions", [{"start": 0, "end": 1, "text": "Γεια"}])
    workdir = app.DATA_DIR / ID
    workdir.mkdir(parents=True)
    (workdir / "transcript.txt").write_text("Γεια", encoding="utf-8")
    with TestClient(app.app) as client:
        yield client, workdir


def change_revision(value):
    with sqlite3.connect(library.DB_FILE) as conn:
        conn.execute("UPDATE transcripts SET updated_at=?, title='Newer' WHERE id=?", (value, ID))


def snapshot():
    with sqlite3.connect(library.DB_FILE) as conn:
        return (conn.execute("SELECT * FROM transcripts").fetchall(),
                conn.execute("SELECT * FROM batch_queue_items").fetchall())


@pytest.mark.parametrize("actual,expected", [
    (200.25, "100.25"), (200.25, "unavailable"), (200.25, "nan"),
    (200.25, "inf"), (200.25, "-1"), (200.25, ""),
    (sqlite3.Binary(b"damaged"), "200.25"), (200.25, "garbage"),
])
def test_conflict_preserves_transcript_journal_and_exports(saved, actual, expected):
    client, workdir = saved
    change_revision(actual)
    before = snapshot()
    response = client.delete(f"/api/library/{ID}", params={
        "source_fingerprint": FINGERPRINT, "expected_updated_at": expected})
    assert response.status_code == 409, response.text
    assert snapshot() == before
    assert (workdir / "transcript.txt").read_text(encoding="utf-8") == "Γεια"


@pytest.mark.parametrize("actual,expected", [
    (200.25, "200.25"), (0, "0"), (sqlite3.Binary(b"damaged"), "unavailable"),
    (200.25, None),
])
def test_matching_revision_or_legacy_delete(saved, actual, expected):
    client, workdir = saved
    change_revision(actual)
    params = {"source_fingerprint": FINGERPRINT}
    if expected is not None:
        params["expected_updated_at"] = expected
    response = client.delete(f"/api/library/{ID}", params=params)
    assert response.status_code == 200, response.text
    assert not snapshot()[0]
    assert not workdir.exists()
    assert client.delete(f"/api/library/{ID}", params=params).status_code == 404
