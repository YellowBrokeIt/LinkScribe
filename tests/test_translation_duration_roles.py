"""Fail closed when an elapsed duration is translated as a future start delay."""
from copy import deepcopy

import pytest

import enhancements as ai


@pytest.fixture(autouse=True)
def clean_translation_environment(monkeypatch):
    for name in (
        "LINKSCRIBE_TRANSLATION_MODEL", "LINKSCRIBE_TRANSLATION_BACKEND",
        "LINKSCRIBE_OLLAMA_MODEL", "LINKSCRIBE_OLLAMA_URL",
        "LINKSCRIBE_OLLAMA_THREADS", "LINKSCRIBE_OLLAMA_RETAIN_MODELS",
    ):
        monkeypatch.delenv(name, raising=False)


def translate(monkeypatch, source_text, translated_text, *, source_language, target):
    calls = []

    def respond(payload):
        calls.append(deepcopy(payload))
        return {"translations": [translated_text]}

    monkeypatch.setattr(ai, "_ollama", respond)
    source = [{"start": 0.0, "end": 10.0, "text": source_text}]
    before = deepcopy(source)
    result = ai.translate_segments(source, target, source_language)
    assert source == before
    assert len(calls) == 1
    return result, calls[0]


def test_english_elapsed_duration_is_not_saved_as_greek_start_delay(monkeypatch):
    with pytest.raises(ai.EnhancementError, match="elapsed duration"):
        translate(
            monkeypatch, "Transcription took 12 minutes.",
            "Η απομαγνητοφώνηση ξεκίνησε σε 12 λεπτά.",
            source_language="en", target="el",
        )


def test_greek_elapsed_duration_is_not_saved_as_english_start_delay(monkeypatch):
    with pytest.raises(ai.EnhancementError, match="elapsed duration"):
        translate(
            monkeypatch, "Η επεξεργασία διήρκεσε 12 λεπτά.",
            "The processing started in 12 minutes.",
            source_language="el", target="en",
        )


def test_correct_elapsed_duration_translation_is_accepted(monkeypatch):
    result, request = translate(
        monkeypatch, "Transcription took 12 minutes.",
        "Η απομαγνητοφώνηση διήρκεσε 12 λεπτά.",
        source_language="en", target="el",
    )
    assert result[0]["text"] == "Η απομαγνητοφώνηση διήρκεσε 12 λεπτά."
    assert "Preserve elapsed durations as durations" in request["messages"][0]["content"]


def test_greek_duration_gets_english_target_guidance(monkeypatch):
    result, request = translate(
        monkeypatch, "Η επεξεργασία διήρκεσε 12 λεπτά.",
        "The processing lasted 12 minutes.",
        source_language="el", target="en",
    )
    assert result[0]["text"] == "The processing lasted 12 minutes."
    assert "do not change that elapsed duration into a future start delay" in request["messages"][0]["content"]


def test_future_start_time_is_not_mistaken_for_elapsed_duration(monkeypatch):
    result, request = translate(
        monkeypatch, "The recording starts in 12 minutes.",
        "Η εγγραφή ξεκινά σε 12 λεπτά.",
        source_language="en", target="el",
    )
    assert result[0]["text"] == "Η εγγραφή ξεκινά σε 12 λεπτά."
    assert "Preserve elapsed durations as durations" not in request["messages"][0]["content"]


def test_separate_same_value_future_start_time_is_preserved(monkeypatch):
    result, _request = translate(
        monkeypatch,
        "The process took 12 minutes. The next recording starts in 12 minutes.",
        "Η διαδικασία διήρκεσε 12 λεπτά. Η επόμενη ηχογράφηση ξεκινά σε 12 λεπτά.",
        source_language="en", target="el",
    )
    assert "ξεκινά σε 12 λεπτά" in result[0]["text"]
