"""Replay saved output from failed native run 48825072424 (no new inference)."""
from copy import deepcopy
import json
from pathlib import Path
import sys

import pytest
from fastapi.testclient import TestClient

import app
import enhancements
import library

sys.path.insert(0, str(Path(__file__).parent))
from smoke_real_speaker_app import verify_saved_outputs

# Actual recognized segments retained in workflow artifact 16545085506.
# LibriSpeech / LibriVox readings, CC BY 4.0, original plan attribution retained.
SOURCE = [
    {'start': 0.0, 'end': 1.18, 'text': 'There', 'speaker': 'Unknown speaker'},
    {'start': 1.18, 'end': 6.68, 'text': 'is no danger of the modern commentators on the Thimeas falling into the absurdities', 'speaker': 'Speaker 1'},
    {'start': 6.68, 'end': 8.16, 'text': 'of the Neoplatonists.', 'speaker': 'Speaker 1'},
    {'start': 9.7, 'end': 11.6, 'text': "Jack would become Eva's happy husband", 'speaker': 'Speaker 2'},
    {'start': 11.6, 'end': 12.84, 'text': 'and', 'speaker': 'Unknown speaker'},
    {'start': 12.84, 'end': 14.32, 'text': 'would remain amidst', 'speaker': 'Speaker 2'},
    {'start': 14.32, 'end': 14.56, 'text': 'the', 'speaker': 'Unknown speaker'},
    {'start': 14.56, 'end': 15.56, 'text': 'hurried duties of', 'speaker': 'Speaker 2'},
    {'start': 15.56, 'end': 16.42, 'text': 'the eager world.', 'speaker': 'Speaker 2'},
    {'start': 17.8, 'end': 18.7, 'text': 'In the present day,', 'speaker': 'Speaker 1'},
    {'start': 18.86, 'end': 19.3, 'text': 'we', 'speaker': 'Unknown speaker'},
    {'start': 19.3, 'end': 23.66, 'text': 'are well aware that an ancient philosopher is to be interpreted', 'speaker': 'Speaker 1'},
    {'start': 23.66, 'end': 25.26, 'text': 'from himself and', 'speaker': 'Speaker 1'},
    {'start': 25.26, 'end': 25.92, 'text': 'by...', 'speaker': 'Unknown speaker'},
    {'start': 26.6, 'end': 27.42, 'text': 'Mr. Neverbend', 'speaker': 'Speaker 2'},
    {'start': 27.42, 'end': 28.3, 'text': 'began', 'speaker': 'Unknown speaker'},
    {'start': 28.3, 'end': 31.06, 'text': 'the captain, and I observed that up to that moment', 'speaker': 'Speaker 2'},
    {'start': 31.06, 'end': 31.58, 'text': 'he', 'speaker': 'Unknown speaker'},
    {'start': 31.58, 'end': 32.52, 'text': 'had generally addressed', 'speaker': 'Speaker 2'},
    {'start': 32.52, 'end': 33.0, 'text': 'me as', 'speaker': 'Speaker 2'},
    {'start': 33.0, 'end': 33.68, 'text': 'president.', 'speaker': 'Unknown speaker'},
]
# Actual saved fields, reconstructed as the direct schema (not a raw transport capture).
ECHO = {
    "summary": "A concise factual summary of the transcript in English, at most 8 key points",
    "key_points": ["A list of at most 8 concise key points, each a distinct complete proposition",
                   "Each key point must be a concrete fact from the transcript"],
    "chapter_title": "A short chapter title directly from the transcript",
}


def test_actual_echo_rejected_by_worker_and_source_survives(monkeypatch, tmp_path):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    monkeypatch.setattr(app, "DATA_DIR", tmp_path / "jobs")
    monkeypatch.setattr(app, "jobs", {})
    monkeypatch.setattr(app, "batches", {})
    monkeypatch.setenv("LINKSCRIBE_OLLAMA_MODEL", "qwen3:4b")
    monkeypatch.delenv("LINKSCRIBE_OLLAMA_RETAIN_MODELS", raising=False)
    calls = []

    def reply(path, payload, timeout):
        if enhancements.is_ollama_control_request(payload):
            return {"done": True, "done_reason": "unload"}
        assert path == "/api/chat"
        calls.append(deepcopy(payload))
        return {"done": True, "message": {"content": json.dumps(ECHO)}}

    monkeypatch.setattr(enhancements, "local_ollama_json", reply)
    source = deepcopy(SOURCE)
    job = app._new_job("uploaded:two_speakers_returning.wav", "Retained two-reader output")
    app._enhance_and_save(job.id, source, "en", "local_audio_ai", None, False, "none", True)
    assert len(calls) == 1 and calls[0]["model"] == "qwen3:4b"
    assert source == SOURCE and job.status == "done"
    record = library.get(job.id)
    assert record["segments"] == SOURCE and record["summary"] is None
    assert any("instruction placeholder" in warning for warning in job.warnings)
    assert record["processing_metadata"]["warnings"] == job.warnings
    report = {"complete": False}
    with TestClient(app.app) as client:
        with pytest.raises(AssertionError, match="Missing requested enhancements: summary"):
            verify_saved_outputs(client, app, library, job.id, record, tmp_path, report,
                                 target="none", summary=True, warnings=job.warnings)
    assert report["missing_requested_enhancements"] == ["summary"]
    assert report["backup"]["restore_verified"]
    assert report["separate_process_sqlite"]["matches_saved_record"]
    assert report["enhancement_exports"] == {"summary_md": 404, "summary_json": 404}
    assert report["complete"] is False
