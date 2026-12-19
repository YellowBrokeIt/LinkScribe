"""Replay the native speaker-fragment collapse through the actual app worker."""
from copy import deepcopy
import json

import pytest
from fastapi.testclient import TestClient

import app
import enhancements
import library
from test_combined_echo_worker_replay import SOURCE
from test_translation_entry_collapse import COLLAPSED
from smoke_real_speaker_app import verify_saved_outputs


def test_native_fragment_collapse_retains_original_and_warning(monkeypatch, tmp_path):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    monkeypatch.setattr(app, "DATA_DIR", tmp_path / "jobs")
    monkeypatch.setattr(app, "jobs", {})
    monkeypatch.setattr(app, "batches", {})
    monkeypatch.setenv("LINKSCRIBE_TRANSLATION_MODEL", "qwen3:4b")
    monkeypatch.setenv("LINKSCRIBE_TRANSLATION_BACKEND", "ollama")
    monkeypatch.setenv("LINKSCRIBE_OLLAMA_THREADS", "4")
    monkeypatch.delenv("LINKSCRIBE_OLLAMA_RETAIN_MODELS", raising=False)
    source = deepcopy(SOURCE)
    calls = []
    # All three replies are from actual native artifact 16573639537. The
    # current production retry prompt differs from the experimental raw one.
    replies = iter([[row["text"] for row in source[:12]], COLLAPSED,
                    [row["text"] for row in source[12:]]])

    def reply(path, payload, timeout):
        if enhancements.is_ollama_control_request(payload):
            return {"done": True, "done_reason": "unload"}
        assert path == "/api/chat"
        calls.append(deepcopy(payload))
        return {"done": True, "done_reason": "stop", "message": {
            "content": json.dumps({"translations": next(replies)})}}

    monkeypatch.setattr(enhancements, "local_ollama_json", reply)
    job = app._new_job("uploaded:two_speakers_returning.wav", "Retained two-reader output")
    app._enhance_and_save(job.id, source, "en", "local_audio_ai", None, False, "el", False)
    assert len(calls) == 2
    assert source == SOURCE and job.status == "done"
    record = library.get(job.id)
    assert record["segments"] == SOURCE and record["translations"] == {}
    assert any("collapsed multiple substantial" in warning for warning in job.warnings)
    assert record["processing_metadata"]["warnings"] == job.warnings
    report = {"complete": False}
    with TestClient(app.app) as client:
        with pytest.raises(AssertionError, match="Missing requested enhancements: translation"):
            verify_saved_outputs(client, app, library, job.id, record, tmp_path, report,
                                 target="el", summary=False, warnings=job.warnings)
    assert report["missing_requested_enhancements"] == ["translation"]
    assert report["backup"]["restore_verified"]
    assert report["separate_process_sqlite"]["matches_saved_record"]
    assert report["enhancement_exports"] == {"translation_txt": 404, "translation_srt": 404,
                                             "translation_vtt": 404, "translation_json": 404}
    assert report["complete"] is False
