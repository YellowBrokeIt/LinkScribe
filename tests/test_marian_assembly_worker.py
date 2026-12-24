"""Verify early native translation rejection through the real saved-job path."""
from copy import deepcopy
from functools import lru_cache

import pytest
from fastapi.testclient import TestClient

import app
import library
import marian_translation as mt
from smoke_real_speaker_app import verify_saved_outputs
from test_marian_assembly_bound import install


def test_oversized_native_translation_retains_source_after_reload(monkeypatch, tmp_path):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    monkeypatch.setattr(app, "DATA_DIR", tmp_path / "jobs")
    monkeypatch.setattr(app, "jobs", {})
    monkeypatch.setattr(app, "batches", {})
    monkeypatch.setenv("LINKSCRIBE_TRANSLATION_BACKEND", "marian")
    source = [{"start": 0.125, "end": 40.875, "text": " ".join(f"Sentence {i}." for i in range(40))}]
    before = deepcopy(source)
    calls = install(monkeypatch, ["α" * 4000] * 40, batch_items=None)
    load = lru_cache(maxsize=1)(mt._load_model)
    monkeypatch.setattr(mt, "_load_model", load)
    job = app._new_job("uploaded:example.wav", "Bounded translation")
    app._enhance_and_save(job.id, source, "en", "local_audio_ai", None, False, "el", False)
    assert len(calls) == 1 and len(calls[0]) == 8
    assert load.cache_info().currsize == 0
    assert source == before and job.status == "done"
    record = library.get(job.id)
    assert record["segments"] == before and record["translations"] == {}
    assert any("saved transcript segment limit" in warning for warning in job.warnings)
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
