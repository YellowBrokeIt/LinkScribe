"""Receipt persistence, duplicate safety and lookup; no native media dependencies."""
from concurrent.futures import ThreadPoolExecutor
import sqlite3
import threading

import library
import pytest


@pytest.fixture
def receipt_db(tmp_path, monkeypatch):
    path = tmp_path / "library.sqlite3"
    monkeypatch.setattr(library, "DB_FILE", path)
    return path


@pytest.mark.parametrize("kind", ["link", "upload", "batch"])
def test_receipt_survives_new_connections(receipt_db, kind):
    key, job_id = "a" * 32, "b" * 32
    assert library.get_submission(key) is None
    assert library.reserve_submission(key, kind, job_id)
    assert library.get_submission(key) == {"kind": kind, "id": job_id}
    with sqlite3.connect(receipt_db) as conn:
        assert conn.execute("SELECT request_key,kind,job_id FROM submission_receipts").fetchall() == [(key, kind, job_id)]
    assert not library.reserve_submission(key, "batch", "c" * 32)
    assert library.get_submission(key) == {"kind": kind, "id": job_id}
    assert library.get_submission("d" * 32) is None


def test_concurrent_duplicate_reservations(receipt_db):
    # Prime additive schema before concurrently opening independent connections.
    assert library.get_submission("a" * 32) is None
    barrier = threading.Barrier(8)
    def claim(n):
        job_id = f"{n:032x}"
        barrier.wait(timeout=10)
        return job_id, library.reserve_submission("a" * 32, "link", job_id)
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(claim, range(8)))
    winners = [job_id for job_id, accepted in results if accepted]
    assert len(winners) == 1
    assert library.get_submission("a" * 32) == {"kind": "link", "id": winners[0]}


def test_duplicate_does_not_replace_existing_transcript(receipt_db):
    assert library.reserve_submission("a" * 32, "upload", "b" * 32)
    # Reservation records contain only opaque IDs, not user media or settings.
    with sqlite3.connect(receipt_db) as conn:
        columns = [row[1] for row in conn.execute("PRAGMA table_info(submission_receipts)")]
        assert columns == ["request_key", "kind", "job_id"]
        conn.execute("CREATE TABLE IF NOT EXISTS unrelated_user_data (id TEXT PRIMARY KEY, text TEXT)")
        conn.execute("INSERT INTO unrelated_user_data VALUES ('b', 'original')")
    assert not library.reserve_submission("a" * 32, "link", "b" * 32)
    with sqlite3.connect(receipt_db) as conn:
        assert conn.execute("SELECT text FROM unrelated_user_data").fetchone() == ("original",)


@pytest.fixture
def api_state(receipt_db, tmp_path, monkeypatch):
    import app
    from types import SimpleNamespace
    from fastapi.testclient import TestClient
    media = tmp_path / "media"
    media.mkdir()
    monkeypatch.setattr(app, "DATA_DIR", media)
    monkeypatch.setattr(app, "jobs", {})
    monkeypatch.setattr(app, "batches", {})
    scheduled = []
    def enqueue(*args):
        scheduled.append(args)
    monkeypatch.setattr(app, "pool", SimpleNamespace(submit=enqueue))
    return app, TestClient(app.app), scheduled, media


def submit(client, kind, key=None):
    headers = {} if key is None else {"X-LinkScribe-Submission-Key": key}
    data = {"consent": "true"}
    if kind == "upload":
        return client.post("/api/upload", data=data, files={"file": ("owned.wav", b"audio")}, headers=headers)
    data["urls" if kind == "batch" else "url"] = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    return client.post("/api/" + kind, data=data, headers=headers)


@pytest.mark.parametrize("kind", ["link", "upload", "batch"])
def test_actual_routes_recover_and_reject_duplicate(api_state, kind):
    app, client, scheduled, media = api_state
    key = "a" * 32
    first = submit(client, kind, key)
    assert first.status_code == 200, first.text
    identifier = first.json()["id"]
    # The caller need not have read the POST body to resolve the exact ID.
    receipt = client.get("/api/submissions/" + key)
    assert receipt.status_code == 200 and receipt.json() == {"kind": kind, "id": identifier}
    assert receipt.headers["cache-control"] == "no-store"
    old_paths = sorted(str(p.relative_to(media)) for p in media.rglob("*"))
    old_jobs, old_batches = set(app.jobs), set(app.batches)
    for duplicate_kind in ["link", "upload", "batch"]:
        duplicate = submit(client, duplicate_kind, key)
        assert duplicate.status_code == 409, duplicate.text
        assert client.get("/api/submissions/" + key).json() == receipt.json()
        assert len(scheduled) == 1
        assert set(app.jobs) == old_jobs and set(app.batches) == old_batches
    # The only extra empty directory a rejected batch may create is its shared root.
    assert [p for p in sorted(str(p.relative_to(media)) for p in media.rglob("*")) if p != "batches"] == [p for p in old_paths if p != "batches"]
    app.jobs.clear(); app.batches.clear()
    from fastapi.testclient import TestClient
    assert TestClient(app.app).get("/api/submissions/" + key).json() == receipt.json()


@pytest.mark.parametrize("kind", ["link", "upload", "batch"])
def test_bad_key_no_reservation(api_state, kind):
    app, client, scheduled, media = api_state
    response = submit(client, kind, "wrong")
    assert response.status_code == 400
    assert not scheduled and not app.jobs and not app.batches
    assert not list(media.iterdir())
    assert client.get("/api/submissions/wrong").status_code == 404


@pytest.mark.parametrize("kind", ["link", "upload", "batch"])
def test_storage_failure_leaves_no_work(api_state, kind, monkeypatch):
    app, client, scheduled, media = api_state
    def fail(*args):
        raise sqlite3.OperationalError("owned storage fault")
    monkeypatch.setattr(library, "reserve_submission", fail)
    response = submit(client, kind, "a" * 32)
    assert response.status_code == 503
    assert not scheduled and not app.jobs and not app.batches
    assert all(p.name == "batches" for p in media.rglob("*"))


@pytest.mark.parametrize("kind", ["link", "upload", "batch"])
def test_legacy_client_unchanged(api_state, kind):
    app, client, scheduled, media = api_state
    response = submit(client, kind)
    assert response.status_code == 200 and len(scheduled) == 1
    assert client.get("/api/submissions/" + "a" * 32).status_code == 404


def test_corrupt_receipt_does_not_expose_wrong_id(api_state, receipt_db):
    app, client, scheduled, media = api_state
    assert library.reserve_submission("a" * 32, "link", "bad/id")
    assert client.get("/api/submissions/" + "a" * 32).status_code == 503


def test_batch_journal_failure_rolls_back_receipt(api_state, receipt_db):
    import batch_store
    app, client, scheduled, media = api_state
    key = "a" * 32
    # Fail on the second item after the first INSERT has succeeded.
    with batch_store._db() as conn:
        conn.execute("""CREATE TRIGGER owned_journal_fault BEFORE INSERT ON batch_queue_items
                     WHEN NEW.position=1 BEGIN SELECT RAISE(ABORT, 'owned fault'); END""")
    data = {"consent": "true", "urls": "https://vimeo.com/123456789\nhttps://vimeo.com/987654321"}
    headers = {"X-LinkScribe-Submission-Key": key}
    failed = client.post("/api/batch", data=data, headers=headers)
    assert failed.status_code == 503, failed.text
    assert client.get("/api/submissions/" + key).status_code == 404
    assert not scheduled and not app.jobs and not app.batches
    assert all(p.name == "batches" for p in media.rglob("*"))
    with sqlite3.connect(receipt_db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM batch_queue").fetchone() == (0,)
        assert conn.execute("SELECT COUNT(*) FROM batch_queue_items").fetchone() == (0,)
        conn.execute("DROP TRIGGER owned_journal_fault")
    # Explicit retry after a confirmed pre-dispatch failure is safe.
    recovered = client.post("/api/batch", data=data, headers=headers)
    assert recovered.status_code == 200, recovered.text
    identifier = recovered.json()["id"]
    assert client.get("/api/submissions/" + key).json() == {"kind": "batch", "id": identifier}
    assert len(scheduled) == 1
    with sqlite3.connect(receipt_db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM batch_queue").fetchone() == (1,)
        assert conn.execute("SELECT COUNT(*) FROM batch_queue_items").fetchone() == (2,)
