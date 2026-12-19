"""Replay language-labelled source echoes from native run 50400587030."""
from copy import deepcopy

import pytest
import enhancements as ai

# Exact source and returned message content from artifact 17272123414.
SOURCE = ["Ο Νίκος έστειλε το κείμενο στην Ελένη, όχι στην Έλενα.",
          "Η Ελένη είναι η μεταφράστρια. Ο Νίκος κάνει την ηχογράφηση και η Έλενα ελέγχει τους υπότιτλους."]
ECHOES = [" \nGreek: " + text for text in SOURCE]
GOOD = ["Nikos sent the text to Eleni, not Elena.",
        "Eleni is the translator. Nikos records audio and Elena checks subtitles."]


def records(texts):
    return [{"text": text, "start": i, "end": i + 1, "speaker": "Speaker 2"}
            for i, text in enumerate(texts)]


@pytest.mark.parametrize("replies", [ECHOES, [GOOD[0], ECHOES[1]]])
def test_actual_labelled_copy_rejected_at_final_boundary(replies):
    source = records(SOURCE)
    original = deepcopy(source)
    with pytest.raises(ai.EnhancementError, match="added language label"):
        ai._translation_result(source, records(replies), "el", "en")
    assert source == original


def test_plain_path_fails_before_more_inference(monkeypatch):
    monkeypatch.setenv("LINKSCRIBE_TRANSLATION_BACKEND", "ollama")
    monkeypatch.setenv("LINKSCRIBE_TRANSLATION_MODEL", "translategemma:4b")
    calls = []
    def respond(payload):
        calls.append(payload)
        return ECHOES[len(calls) - 1]
    monkeypatch.setattr(ai, "_ollama", respond)
    source = records(SOURCE)
    original = deepcopy(source)
    with pytest.raises(ai.EnhancementError, match="added language label"):
        ai.translate_segments(source, "en", "el")
    assert len(calls) == 1 and source == original


def test_json_path_rejects_labelled_copy(monkeypatch):
    monkeypatch.setenv("LINKSCRIBE_TRANSLATION_BACKEND", "ollama")
    monkeypatch.setenv("LINKSCRIBE_TRANSLATION_MODEL", "qwen3:4b")
    monkeypatch.setattr(ai, "_ollama", lambda payload: {"translations": ECHOES})
    with pytest.raises(ai.EnhancementError, match="added language label"):
        ai.translate_segments(records(SOURCE), "en", "el")


@pytest.mark.parametrize("before,after,source,target", [
    (SOURCE[0], "Greek: " + GOOD[0], "el", "en"),
    ("Greek: Καλημέρα", "Greek: Good morning", "el", "en"),
    ("Nikos", "English: Nikos", "en", "el"),
    ("It is not ready.", "English: Δεν είναι έτοιμο.", "en", "el"),
])
def test_label_alone_is_not_evidence_of_copy(before, after, source, target):
    assert ai._translation_result(records([before]), records([after]), source, target) == records([after])


@pytest.mark.parametrize("label", ["English:", "Greek:", " english : "])
def test_reverse_direction_labelled_copy(label):
    source = "It is not ready."
    with pytest.raises(ai.EnhancementError, match="added language label"):
        ai._translation_result(records([source]), records([label + source]), "en", "el")


def test_saved_job_retains_source_after_labelled_echo(monkeypatch, tmp_path):
    import app
    import library
    from fastapi.testclient import TestClient
    from smoke_real_speaker_app import verify_saved_outputs

    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    monkeypatch.setattr(app, "DATA_DIR", tmp_path / "jobs")
    monkeypatch.setattr(app, "jobs", {})
    monkeypatch.setattr(app, "batches", {})
    monkeypatch.setenv("LINKSCRIBE_TRANSLATION_MODEL", "translategemma:4b")
    monkeypatch.setenv("LINKSCRIBE_TRANSLATION_BACKEND", "ollama")
    monkeypatch.delenv("LINKSCRIBE_OLLAMA_RETAIN_MODELS", raising=False)
    calls = []

    def reply(path, payload, timeout):
        if ai.is_ollama_control_request(payload):
            return {"done": True, "done_reason": "unload"}
        calls.append(deepcopy(payload))
        return {"done": True, "done_reason": "stop", "message": {
            "content": ECHOES[len(calls) - 1]}}

    monkeypatch.setattr(ai, "local_ollama_json", reply)
    source = records(SOURCE)
    source[0].update(start=0.5, end=5.0)
    source[1].update(start=5.0, end=10.5)
    original = deepcopy(source)
    job = app._new_job("uploaded:greek-dialogue.wav", "Retained Greek dialogue")
    app._enhance_and_save(job.id, source, "el", "local_audio_ai", None, False, "en", False)
    assert len(calls) == 1 and source == original and job.status == "done"
    record = library.get(job.id)
    assert record["segments"] == original and record["translations"] == {}
    assert any("added language label" in warning for warning in job.warnings)
    assert record["processing_metadata"]["warnings"] == job.warnings
    # Exercise the Windows CP1252 default observed in the hosted failure,
    # even when this test runs under a UTF-8 locale on Linux or macOS.
    from pathlib import Path
    read_text = Path.read_text

    def legacy_locale_read(path, *args, **kwargs):
        if path == tmp_path / "transcript.json" and not args and kwargs.get("encoding") is None:
            kwargs["encoding"] = "cp1252"
        return read_text(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", legacy_locale_read)
    report = {"complete": False}
    with TestClient(app.app) as client:
        with pytest.raises(AssertionError, match="Missing requested enhancements: translation"):
            verify_saved_outputs(client, app, library, job.id, record, tmp_path, report,
                                 target="en", summary=False, warnings=job.warnings)
    assert report["missing_requested_enhancements"] == ["translation"]
    assert report["backup"]["restore_verified"]
    assert report["separate_process_sqlite"]["matches_saved_record"]
    assert report["enhancement_exports"] == {"translation_txt": 404, "translation_srt": 404,
                                             "translation_vtt": 404, "translation_json": 404}
    assert report["complete"] is False
