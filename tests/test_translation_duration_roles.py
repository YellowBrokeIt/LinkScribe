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


def test_actual_elapsed_inversion_recovers_with_one_request(monkeypatch):
    # First reply from actual artifact 15493926271; second reply is synthetic.
    source = [
        {"start": 0.0, "end": 5.5, "text": "Maria saved the transcript as a text file; she did not save the original recording.", "speaker": "Speaker 1"},
        {"start": 5.5, "end": 11.0, "text": "Transcription took 12 minutes. Translation into Greek has not started yet.", "speaker": "Speaker 1"},
    ]
    broken = ["Maria αποστήλησε το απομαγνητοφωνημένο κείμενο ως αρχείο κείμενο; δεν αποθήκευσε το αρχικό αυτοκινητό.", "Η απομαγνητοφώνηση ξεκίνησε σε 12 λεπτά. Η μετάφραση στα ελληνικά δεν έχει ξεκινήσει ακόμα."]
    good = ["Η Μαρία αποθήκευσε την απομαγνητοφώνηση ως αρχείο κειμένου· δεν αποθήκευσε την αρχική ηχογράφηση.",
            "Η απομαγνητοφώνηση διήρκεσε 12 λεπτά. Η μετάφραση στα ελληνικά δεν έχει ξεκινήσει ακόμη."]
    calls = []
    replies = iter([broken, good])
    def respond(payload):
        calls.append(deepcopy(payload))
        return {"translations": next(replies)}
    monkeypatch.setattr(ai, "_ollama", respond)
    before = deepcopy(source)
    assert ai.translate_segments(source, "el", "en") == [{**s, "text": t} for s, t in zip(source, good)]
    assert source == before and len(calls) == 2
    assert calls[0]["response_schema"] == calls[1]["response_schema"]
    assert calls[0]["messages"][1] == calls[1]["messages"][1]
    assert "ρήμα διάρκειας" in calls[1]["messages"][0]["content"]


@pytest.mark.parametrize("retry", ["Η διαδικασία ξεκίνησε σε 12 λεπτά.", "Η διαδικασία: 12 λεπτά.", "Η διαδικασία διήρκεσε 13 λεπτά."])
def test_recovery_requires_explicit_same_elapsed_relation(monkeypatch, retry):
    replies = iter(["Η διαδικασία ξεκίνησε σε 12 λεπτά.", retry])
    calls = []
    def respond(payload):
        calls.append(payload)
        return {"translations": [next(replies)]}
    monkeypatch.setattr(ai, "_ollama", respond)
    with pytest.raises(ai.EnhancementError, match="elapsed duration"):
        ai.translate_segments([{"start": 0, "end": 1, "text": "The process took 12 minutes."}], "el", "en")
    assert len(calls) == 2


def test_greek_elapsed_recovery_restores_english_relation(monkeypatch):
    calls = []
    replies = iter(["The process began in 12 minutes.", "The process lasted 12 minutes."])
    def respond(payload):
        calls.append(payload)
        return {"translations": [next(replies)]}
    monkeypatch.setattr(ai, "_ollama", respond)
    source = [{"start": 0, "end": 1, "text": "Η διαδικασία διήρκεσε 12 λεπτά."}]
    assert ai.translate_segments(source, "en", "el") == [{**source[0], "text": "The process lasted 12 minutes."}]
    assert len(calls) == 2


def test_duration_recovery_declines_fragments_and_legitimate_same_value_delay():
    pairs = ai._duration_recovery_pairs
    source = "The process took 12 minutes."
    bad = "Η διαδικασία ξεκίνησε σε 12 λεπτά."
    assert not pairs([source], [bad], [False], "en", "el")
    assert not pairs([source + " The next process starts in 12 minutes."], [bad], [True], "en", "el")
    assert not pairs([source], [bad], [True], None, "el")


def test_duration_retry_shares_budget_with_prior_copy(monkeypatch):
    monkeypatch.setattr(ai, "MAX_TRANSLATION_BATCH_ITEMS", 1)
    copied = "The volunteers checked the final version of the recording."
    replies = iter([copied, "Οι εθελοντές έλεγξαν την τελική έκδοση της ηχογράφησης.", "Η διαδικασία ξεκίνησε σε 12 λεπτά."])
    calls = []
    def respond(payload):
        calls.append(payload)
        return {"translations": [next(replies)]}
    monkeypatch.setattr(ai, "_ollama", respond)
    source = [{"start": 0, "end": 1, "text": copied}, {"start": 1, "end": 2, "text": "The process took 12 minutes."}]
    with pytest.raises(ai.EnhancementError, match="elapsed duration"):
        ai.translate_segments(source, "el", "en")
    assert len(calls) == 3
