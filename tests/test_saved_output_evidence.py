"""Exercise the native QA persistence path through actual local HTTP handlers."""
from pathlib import Path
import sys

import pytest
from fastapi.testclient import TestClient

import app
import library

sys.path.insert(0, str(Path(__file__).parent))
from smoke_real_speaker_app import verify_saved_outputs


@pytest.mark.parametrize("translation,summary,target,request_summary,missing", [
    (False, False, "el", True, ["translation", "summary"]),
    (False, True, "el", True, ["translation"]),
    (True, False, "el", True, ["summary"]),
    (True, True, "el", True, []),
    (False, False, "none", False, []),
])
def test_saved_outputs_are_checked_before_enhancement_failure(
        monkeypatch, tmp_path, translation, summary, target, request_summary, missing):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    monkeypatch.setattr(app, "DATA_DIR", tmp_path / "jobs")
    monkeypatch.setattr(app, "jobs", {})
    monkeypatch.setattr(app, "batches", {})
    identifier = "a" * 32
    segments = [{"start": 0, "end": 2, "text": "A short statement.", "speaker": "Speaker 1"}]
    translations = {"el": [{**segments[0], "text": "Μια σύντομη δήλωση."}]} if translation else {}
    generated_summary = {"summary": "A statement.", "key_points": ["A statement was made."],
                         "chapters": [{"start": 0, "title": "Statement"}]} if summary else None
    warnings = ["An optional enhancement failed."] if missing else []
    library.save(identifier, "uploaded:voice.wav", "Owned recording", "en", "local_audio_ai", segments,
                 translations, generated_summary, processing_metadata={"warnings": warnings})
    record = library.get(identifier)
    app.jobs[identifier] = app.Job(id=identifier, workdir=tmp_path / "jobs" / identifier,
                                   source=record["source"], status="done", library_id=identifier)
    report = {"complete": False}
    with TestClient(app.app) as client:
        if missing:
            with pytest.raises(AssertionError, match="Missing requested enhancements"):
                verify_saved_outputs(client, app, library, identifier, record, tmp_path, report,
                                     target=target, summary=request_summary, warnings=warnings)
        else:
            verify_saved_outputs(client, app, library, identifier, record, tmp_path, report,
                                 target=target, summary=request_summary, warnings=warnings)
        assert client.get(f"/api/jobs/{identifier}/download/json").status_code == 404
        assert client.get(f"/api/library/{identifier}").json() == record
    assert report["complete"] is False  # Only the caller may mark all gates complete.
    assert report["missing_requested_enhancements"] == missing
    assert set(report["exports"]) == {"json", "srt", "vtt", "txt", "zip"}
    assert report["durable_download_after_job_eviction"]
    assert report["separate_process_sqlite"]["matches_saved_record"]
    assert report["backup"]["restore_verified"]
    expected = {}
    if target != "none":
        expected.update({f"translation_{fmt}": 200 if translation else 404 for fmt in ("txt", "srt", "vtt", "json")})
    if request_summary:
        expected.update({f"summary_{fmt}": 200 if summary else 404 for fmt in ("md", "json")})
    assert report["enhancement_exports"] == expected
