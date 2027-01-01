"""A live job must never be rebound to a different saved recording."""
import hashlib
import io
import json
import sqlite3
import time
import zipfile

import pytest
from fastapi.testclient import TestClient

import app
import library
from test_process_restart_workflow import FIRST, DENIED, get, post, server, wait_done

ORIGINAL = [{"start": 0, "end": 1, "text": "Original recording"}]
REPLACEMENT = [{"start": 0, "end": 1, "text": "Άλλη εγγραφή"}]
OTHER = "https://www.youtube.com/watch?v=OtherSrc01A"


@pytest.fixture
def completed(monkeypatch, tmp_path):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    monkeypatch.setattr(app, "DATA_DIR", tmp_path / "jobs")
    monkeypatch.setattr(app, "jobs", {})
    monkeypatch.setattr(app, "batches", {})
    job = app._new_job(FIRST, "Original")
    app._write_exports(job.id, ORIGINAL, "en", "youtube_captions")
    with TestClient(app.app) as client:
        yield client, job


def replace_source(job):
    with library._transaction() as conn:
        conn.execute("DELETE FROM transcripts WHERE id=?", (job.id,))
    library.save(job.id, OTHER, "Replacement", "el", "youtube_captions", REPLACEMENT)


def assert_unbound(detail):
    assert detail["status"] == "error"
    assert not detail["preview"] and not detail["library_id"]
    assert not detail["extras"] and not detail["warnings"] and detail["segments"] == 0


@pytest.mark.parametrize("damage", ["different", "missing", "blob", "pointer"])
def test_poll_checks_native_source_without_reading_payload(completed, monkeypatch, damage):
    client, job = completed
    path = f"/api/jobs/{job.id}"
    assert get(client, path).json()["status"] == "done"
    if damage == "different":
        replace_source(job)
    elif damage == "pointer":
        other = "b" * 32
        library.save(other, FIRST, "Different job", "en", "youtube_captions", ORIGINAL)
        job.library_id = other
    else:
        with library._transaction() as conn:
            if damage == "missing":
                conn.execute("DELETE FROM transcripts WHERE id=?", (job.id,))
            else:
                conn.execute("UPDATE transcripts SET source=CAST(source AS BLOB) WHERE id=?", (job.id,))
    def forbidden(*args, **kwargs):
        raise AssertionError("Polling must not load a full transcript")
    monkeypatch.setattr(library, "get", forbidden)
    assert_unbound(get(client, path).json())
    assert job.status == "done"  # do not mutate the live worker or durable row


@pytest.mark.parametrize("wrong_pointer", [False, True])
def test_job_download_cannot_serve_unrelated_saved_record(completed, wrong_pointer):
    client, job = completed
    path = f"/api/jobs/{job.id}/download"
    assert "Original recording" in get(client, path + "/txt").text
    if wrong_pointer:
        other = "b" * 32
        library.save(other, FIRST, "Another job", "el", "youtube_captions", REPLACEMENT)
        job.library_id = other
    else:
        replace_source(job)
    for fmt in ("txt", "json", "zip"):
        assert client.get(path + "/" + fmt).status_code == 409
    assert "Άλλη εγγραφή" in get(client, f"/api/library/{job.library_id}/download/txt").text


def test_unrelated_library_edit_does_not_refresh_live_job(completed):
    client, job = completed
    replace_source(job)
    path = f"/api/library/{job.id}"
    replacement = get(client, path).json()
    r = client.put(path, json={"title": "Edited replacement", "segments": replacement["segments"],
                               "expected_updated_at": replacement["updated_at"]})
    assert r.status_code == 200, r.text
    replacement = get(client, path).json()
    assert replacement["title"] == "Edited replacement"
    translated = post(client, path + "/generate/el", params={"expected_updated_at": replacement["updated_at"]})
    assert translated["translations"]["el"] == REPLACEMENT
    highlighted = post(client, path + "/highlights", params={"expected_updated_at": translated["updated_at"]})
    assert highlighted["highlights"]["source_sha256"]
    assert job.title == "Original" and job.preview == "Original recording"
    assert not job.extras["highlights"] and not job.extras["translation_languages"]
    assert_unbound(get(client, f"/api/jobs/{job.id}").json())



@pytest.mark.parametrize("encoding", ["UTF-8", "UTF-16le", "UTF-16be"])
def test_native_identity_does_not_coerce_blob_or_truncate_nul(monkeypatch, tmp_path, encoding):
    db = tmp_path / "Greek # database.sqlite3"
    monkeypatch.setattr(library, "DB_FILE", db)
    identifier = "a" * 32
    source = "uploaded:α\x00β.wav"
    assert library.source_identity_matches(identifier, source) is None
    assert not db.exists()
    with sqlite3.connect(db) as conn:
        conn.execute(f'PRAGMA encoding="{encoding}"')
    library.save(identifier, source, "Owned", "en", "saved", ORIGINAL)
    assert library.source_identity_matches(identifier, source) is True
    assert library.source_identity_matches(identifier, "uploaded:α\x00γ.wav") is False
    assert library.source_identity_matches(identifier, "uploaded:α") is False
    with library._transaction() as conn:
        conn.execute("UPDATE transcripts SET source=CAST(source AS BLOB)")
    assert library.source_identity_matches(identifier, source) is False


def test_busy_database_poll_is_retryable_and_does_not_rewrite_job(completed):
    client, job = completed
    path = f"/api/jobs/{job.id}"
    with sqlite3.connect(library.DB_FILE) as conn:
        conn.execute("PRAGMA journal_mode=DELETE")
        conn.execute("BEGIN EXCLUSIVE")
        started = time.monotonic()
        response = client.get(path)
        assert response.status_code == 503
        assert time.monotonic() - started < 5
        assert "Original recording" not in response.text
    assert get(client, path).json()["status"] == "done"
    assert job.status == "done"


def legacy_replacement(identifier):
    import library_backup
    record = {"id": identifier, "source": OTHER, "title": "Replacement", "language": "el",
              "method": "youtube_captions", "segments": REPLACEMENT, "translations": {},
              "summary": None, "created_at": 1700000000.0, "updated_at": 1700000001.0}
    payload = json.dumps({"format": library_backup.FORMAT, "version": 1, "records": [record]}).encode()
    manifest = {"format": library_backup.FORMAT, "version": 1, "records": 1,
                "sha256": hashlib.sha256(payload).hexdigest()}
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as zipped:
        zipped.writestr("manifest.json", json.dumps(manifest))
        zipped.writestr("transcripts.json", payload)
    return output.getvalue()


def test_real_http_batch_library_replacement_and_restart(tmp_path):
    directory = tmp_path / "source"
    with server(directory, 1) as (client, first_pid):
        batch = post(client, "/api/batch", data={"consent": "true", "mode": "captions",
                     "urls": FIRST + "\n" + DENIED})["id"]
        batch_path = f"/api/batches/{batch}"
        status = wait_done(client, batch_path)
        identifier = status["jobs"][0]["library_id"]
        job_path = f"/api/jobs/{identifier}"
        library_path = f"/api/library/{identifier}"
        assert get(client, job_path).json()["status"] == "done"
        assert get(client, job_path + "/download/zip").status_code == 200
        # Simulate another local database process removing the library row,
        # leaving this process's completed job and durable batch journal intact.
        with sqlite3.connect(directory / "library.sqlite3") as conn:
            conn.execute("DELETE FROM transcripts WHERE id=?", (identifier,))
        assert post(client, "/api/library/restore", files={"file": ("backup.zip", legacy_replacement(identifier))})["imported"] == 1
        assert_unbound(get(client, job_path).json())
        assert client.get(job_path + "/download/zip").status_code == 409
        assert "Άλλη εγγραφή" in get(client, library_path + "/download/txt").text
        status = get(client, batch_path).json()
        assert status["jobs"][0]["status"] == "error" and not status["jobs"][0]["library_id"]
        assert status["failed_sources"] == [DENIED]
    with server(directory, 2) as (client, second_pid):
        assert second_pid != first_pid
        assert get(client, library_path).json()["source"] == OTHER
        assert get(client, batch_path).json()["jobs"][0]["status"] == "error"
        assert client.get(job_path + "/download/zip").status_code == 404
