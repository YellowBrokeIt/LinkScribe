"""Saved subtitle warnings and actual downloads agree after a server restart."""
import io
import sqlite3
import zipfile

import pytest
from fastapi.testclient import TestClient

import app
import batch_store
import library


@pytest.mark.parametrize("text,srt_status,vtt_status", [
    ("Καλημέρα κόσμε", 200, 200),
    ("Literal <b>λέξη</b>", 422, 200),
    ("A\0B", 422, 422),
])
def test_saved_batch_warning_and_download_agree(tmp_path, monkeypatch, text, srt_status, vtt_status):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    monkeypatch.setattr(app, "DATA_DIR", tmp_path / "jobs")
    monkeypatch.setattr(app, "jobs", {})
    monkeypatch.setattr(app, "batches", {})
    bid, jid = "a" * 32, "b" * 32
    source = "https://vimeo.com/12345671"
    batch_store.create(bid, [dict(id=jid, source=source, title="Saved")], {})
    old = f"transcript.srt / transcript.vtt unavailable: {library.SUBTITLE_NUL_MESSAGE}"
    library.save(jid, source, "Saved", "el", "asr", [{"start": 0, "end": 1, "text": text}],
                 processing_metadata={"warnings": [old]})
    assert batch_store.mark_item(jid, "done", library_id=jid) == "done"
    batch_store.mark_batch(bid, "done")
    expected = ([] if srt_status == 200 else [old] if vtt_status == 422 else
                [f"transcript.srt unavailable: {library.SRT_MARKUP_TEXT_MESSAGE}"])

    def raw():
        with sqlite3.connect(library.DB_FILE) as conn:
            return conn.execute("SELECT * FROM transcripts WHERE id=?", (jid,)).fetchone()

    before = raw()
    for _ in range(2):
        app.jobs.clear()
        app.batches.clear()
        with TestClient(app.app) as client:
            detail = client.get(f"/api/library/{jid}")
            assert detail.status_code == 200
            assert detail.json()["processing_metadata"]["warnings"] == expected
            batch = client.get(f"/api/batches/{bid}").json()
            assert batch["jobs"][0]["warnings"] == expected
            assert batch["with_warnings"] == bool(expected)
            history = client.get("/api/batches").json()["items"]
            assert history[0]["with_warnings"] == bool(expected)
            prefix = f"/api/library/{jid}/download"
            assert client.get(prefix + "/srt").status_code == srt_status
            vtt = client.get(prefix + "/vtt")
            assert vtt.status_code == vtt_status
            if vtt_status == 200 and "<b>" in text:
                assert "&lt;b&gt;λέξη&lt;/b&gt;" in vtt.text
            response = client.get(prefix + "/zip")
            assert response.status_code == 200
            with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
                assert ("transcript.srt" in archive.namelist()) == (srt_status == 200)
                assert ("transcript.vtt" in archive.namelist()) == (vtt_status == 200)
                assert "transcript.txt" in archive.namelist()
            assert raw() == before
