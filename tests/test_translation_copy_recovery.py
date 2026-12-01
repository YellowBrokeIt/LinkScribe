"""Bounded copy recovery; observed input, synthetic model replies, no quality claim."""
from copy import deepcopy
import json

import pytest
import enhancements as ai


@pytest.fixture(autouse=True)
def clean_settings(monkeypatch):
    for key in ("LINKSCRIBE_TRANSLATION_MODEL", "LINKSCRIBE_TRANSLATION_BACKEND",
                "LINKSCRIBE_OLLAMA_MODEL", "LINKSCRIBE_OLLAMA_RETAIN_MODELS"):
        monkeypatch.delenv(key, raising=False)


# Actual retained source/identity response from workflow artifact 15433624963.
SOURCE = ["The receipt shows €12.50 for 2 items. The separate transfer is 5,000 sats, not 500 sats.",
          "The note mentions Bitcoin. It does not say that euros and sats are the same unit."]
GREEK = ["Η απόδειξη δείχνει €12,50 για 2 είδη. Η ξεχωριστή μεταφορά είναι 5000 sats, όχι 500 sats.",
         "Η σημείωση αναφέρει Bitcoin. Δεν λέει ότι τα ευρώ και τα sats είναι η ίδια μονάδα."]


def segments(texts):
    return [{"start": i, "end": i + 1, "text": text, "speaker": "Speaker 1"}
            for i, text in enumerate(texts)]


def install(monkeypatch, replies):
    calls = []
    replies = iter(replies)

    def reply(payload):
        calls.append(deepcopy(payload))
        return {"translations": next(replies)}

    monkeypatch.setattr(ai, "_ollama", reply)
    return calls


def test_observed_whole_copy_recovers_only_the_same_batch(monkeypatch):
    source = segments(SOURCE)
    before = deepcopy(source)
    calls = install(monkeypatch, [SOURCE, GREEK])
    assert ai.translate_segments(source, "el", "en") == segments(GREEK)
    assert source == before and len(calls) == 2
    assert calls[0]["messages"][1] == calls[1]["messages"][1]
    assert calls[0]["response_schema"] == calls[1]["response_schema"]
    assert calls[0]["task"] == calls[1]["task"] == "translation"
    assert calls[0]["messages"][0] != calls[1]["messages"][0]
    assert "Μην επιστρέφεις" in calls[1]["messages"][0]["content"]
    assert "without thousands separators" in calls[1]["messages"][0]["content"]


def test_repeat_copy_stops_after_one_retry(monkeypatch):
    source = segments(SOURCE)
    before = deepcopy(source)
    calls = install(monkeypatch, [SOURCE, SOURCE])
    with pytest.raises(ai.EnhancementError, match="original text unchanged"):
        ai.translate_segments(source, "el", "en")
    assert len(calls) == 2 and source == before


def test_retry_in_other_direction_and_whitespace_copy(monkeypatch):
    calls = install(monkeypatch, [[text.replace(" ", "  ") for text in GREEK], SOURCE])
    assert ai.translate_segments(segments(GREEK), "en", "el") == segments(SOURCE)
    assert len(calls) == 2
    assert "Do not copy the original Greek prose" in calls[1]["messages"][0]["content"]


def test_second_copied_batch_cannot_consume_another_retry(monkeypatch):
    monkeypatch.setattr(ai, "MAX_TRANSLATION_BATCH_ITEMS", 1)
    calls = install(monkeypatch, [[SOURCE[0]], [GREEK[0]], [SOURCE[1]]])
    with pytest.raises(ai.EnhancementError, match="original text unchanged"):
        ai.translate_segments(segments(SOURCE), "el", "en")
    assert len(calls) == 3


def test_successful_first_batch_is_not_replayed(monkeypatch):
    monkeypatch.setattr(ai, "MAX_TRANSLATION_BATCH_ITEMS", 1)
    calls = install(monkeypatch, [[GREEK[0]], [SOURCE[1]], [GREEK[1]]])
    assert ai.translate_segments(segments(SOURCE), "el", "en") == segments(GREEK)
    assert len(calls) == 3
    assert calls[1]["messages"][1] == calls[2]["messages"][1]
    assert calls[0]["messages"][1] != calls[1]["messages"][1]


def test_recovered_response_still_passes_all_existing_number_guards(monkeypatch):
    calls = install(monkeypatch, [SOURCE, [GREEK[0].replace("5000", "50000"), GREEK[1]]])
    with pytest.raises(ai.EnhancementError, match="numeric value"):
        ai.translate_segments(segments(SOURCE), "el", "en")
    assert len(calls) == 2


@pytest.mark.parametrize("texts", [["Anna", "John", "Maria", "Nikos", "Eleni", "Sofia"],
                                    ["24 / 100 — €39.60"], ["OK"],
                                    ["The sentence is already written in English.", "Η πρόταση έχει ήδη μεταφραστεί στα ελληνικά."]])
def test_names_numbers_short_terms_and_mixed_language_do_not_trigger_retry(texts):
    assert not ai._copied_translation_batch(texts, texts, "en", "el")


def test_unknown_source_does_not_trigger_retry():
    assert not ai._copied_translation_batch(SOURCE, SOURCE, None, "el")


def test_real_transport_boundary_preserves_model_limits_and_cleanup(monkeypatch):
    calls = []
    replies = iter([SOURCE, GREEK])

    def transport(path, payload=None, timeout=1.5):
        assert path == "/api/chat"
        calls.append((deepcopy(payload), timeout))
        if ai.is_ollama_control_request(payload):
            return {"done": True, "done_reason": "unload"}
        return {"done": True, "done_reason": "stop", "message": {
            "content": json.dumps({"translations": next(replies)})}}

    monkeypatch.setattr(ai, "local_ollama_json", transport)
    assert ai.translate_segments(segments(SOURCE), "el", "en") == segments(GREEK)
    assert len(calls) == 3
    first, second = calls[0][0], calls[1][0]
    for key in ("model", "options", "format", "think", "stream"):
        assert first[key] == second[key]
    assert first["options"]["num_predict"] == 2048
    assert calls[0][1] == calls[1][1] == 240
    assert ai.is_ollama_control_request(calls[2][0]) and calls[2][1] == 5
