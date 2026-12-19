"""Terminal batch failures must not hide durable transcripts or their report."""
import io
import json
import zipfile

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import app
import batch_store
import library

BATCH = "a" * 32
IDS = [str(n) * 32 for n in range(1, 6)]
SEGMENTS = [{"start": 0.0, "end": 1.0, "text": "Ελληνικά", "speaker": "Speaker 1"}]


@pytest.mark.parametrize("status", ["done", "error", "queued", "working"])
def test_terminal_batch_archive(monkeypatch, tmp_path, status):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    items = [dict(id=identifier, source=f"https://vimeo.com/{12345671+i}",
                  title="Ελληνικά") for i, identifier in enumerate(IDS)]
    batch_store.create(BATCH, items, {})
    for i in (0, 1, 3, 4):
        item = items[i]
        library.save(item["id"], item["source"], item["title"], "el", "local_audio_ai",
                     SEGMENTS, translations={"en": [{**SEGMENTS[0], "text": "Greek"}]},
                     summary={"summary": "Greek.", "key_points": ["Greek"],
                              "chapters": [{"start": 0.0, "title": "Greek"}]})
    batch_store.mark_item(IDS[0], "done", library_id=IDS[0])
    batch_store.mark_item(IDS[1], "working")
    batch_store.mark_item(IDS[3], "error", error="Previous failure")
    batch_store.mark_item(IDS[4], "working")
    batch_store.mark_batch(BATCH, status)
    with library._transaction() as conn:
        conn.execute("UPDATE transcripts SET segments='{' WHERE id=?", (IDS[4],))
        if status == "error":
            conn.execute("UPDATE batch_queue SET options='{' WHERE id=?", (BATCH,))
        before = [tuple(row) for row in conn.execute("SELECT * FROM transcripts ORDER BY id")]
        journal = [tuple(row) for row in conn.execute("SELECT * FROM batch_queue_items ORDER BY position")]
        parent = [tuple(row) for row in conn.execute("SELECT * FROM batch_queue")]
    site = FastAPI()
    site.get("/api/batches/{batch_id}/download")(app.batch_download)
    with TestClient(site) as client:
        response = client.get(f"/api/batches/{BATCH}/download")
    if status in {"queued", "working"}:
        assert response.status_code == 404
    else:
        assert response.status_code == 200
        with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
            assert archive.testzip() is None
            report = json.loads(archive.read("batch-report.json"))
            assert report["batch_status"] == status
            assert "Speaker 1: Ελληνικά" in archive.read("01_11111111/transcript.txt").decode()
            if status == "error":
                assert report["options_warning"] == batch_store.UNREADABLE_OPTIONS
                assert (report["unfinished"], report["completed"], report["failed"]) == (1, 4, 2)
                recovered = report["items"][1]
                assert recovered["status"] == "done" and recovered["journal_status"] == "working"
                assert any("recovered for export only" in w for w in recovered["warnings"])
                assert report["items"][4]["status"] == "error"
                assert {"02_22222222/summary.md", "02_22222222/translation_en.vtt"} <= set(archive.namelist())
                assert not any(n.startswith("04_") for n in archive.namelist())
            else:
                assert report["unfinished"] == 3
                assert not any(n.startswith("02_") for n in archive.namelist())
    with library._transaction() as conn:
        assert [tuple(row) for row in conn.execute("SELECT * FROM transcripts ORDER BY id")] == before
        assert [tuple(row) for row in conn.execute("SELECT * FROM batch_queue_items ORDER BY position")] == journal
        assert [tuple(row) for row in conn.execute("SELECT * FROM batch_queue")] == parent
