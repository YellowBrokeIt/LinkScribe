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


MASKED_SOURCE = ["The receipt shows [[LSAMT_A]] for 2 items. The separate transfer is [[LSAMT_B]], not [[LSAMT_C]].",
                 SOURCE[1]]
MASKED_GREEK = ["Η απόδειξη δείχνει [[LSAMT_A]] για 2 είδη. Η ξεχωριστή μεταφορά είναι [[LSAMT_B]], όχι [[LSAMT_C]].",
                GREEK[1]]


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
    calls = install(monkeypatch, [SOURCE, MASKED_GREEK])
    assert ai.translate_segments(source, "el", "en") == segments(GREEK)
    assert source == before and len(calls) == 2
    assert json.loads(calls[1]["messages"][1]["content"].split("JSON input: ", 1)[1]) == [
        {"id": i, "text": text} for i, text in enumerate(MASKED_SOURCE)]
    assert calls[0]["response_schema"] == calls[1]["response_schema"]
    assert calls[0]["task"] == calls[1]["task"] == "translation"
    assert calls[0]["messages"][0] != calls[1]["messages"][0]
    assert "Μην επιστρέφεις" in calls[1]["messages"][0]["content"]
    assert "without thousands separators" in calls[1]["messages"][0]["content"]


def test_repeat_copy_stops_after_one_retry(monkeypatch):
    source = segments(SOURCE)
    before = deepcopy(source)
    calls = install(monkeypatch, [SOURCE, MASKED_SOURCE])
    with pytest.raises(ai.EnhancementError, match="original text unchanged"):
        ai.translate_segments(source, "el", "en")
    assert len(calls) == 2 and source == before


def test_retry_in_other_direction_and_whitespace_copy(monkeypatch):
    calls = install(monkeypatch, [[text.replace(" ", "  ") for text in GREEK], MASKED_SOURCE])
    assert ai.translate_segments(segments(GREEK), "en", "el") == segments([SOURCE[0].replace("5,000", "5000"), SOURCE[1]])
    assert len(calls) == 2
    assert "Do not copy the original Greek prose" in calls[1]["messages"][0]["content"]


def test_second_copied_batch_cannot_consume_another_retry(monkeypatch):
    monkeypatch.setattr(ai, "MAX_TRANSLATION_BATCH_ITEMS", 1)
    calls = install(monkeypatch, [[SOURCE[0]], [MASKED_GREEK[0]], [SOURCE[1]]])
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
    calls = install(monkeypatch, [SOURCE, [MASKED_GREEK[0].replace("2 είδη", "20 είδη"), MASKED_GREEK[1]]])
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
    replies = iter([SOURCE, MASKED_GREEK])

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


@pytest.mark.parametrize("bad", [
    [MASKED_GREEK[0].replace("[[LSAMT_A]]", "€12,50"), MASKED_GREEK[1]],
    [MASKED_GREEK[0] + " [[LSAMT_A]]", MASKED_GREEK[1]],
    [MASKED_GREEK[0].replace("[[LSAMT_A]]", ""), MASKED_GREEK[1] + " [[LSAMT_A]]"],
    [MASKED_GREEK[0].replace("[[LSAMT_A]]", "[[lsamt_a]]"), MASKED_GREEK[1]],
    [MASKED_GREEK[0] + " [[LSAMT_Z]]", MASKED_GREEK[1]],
    [MASKED_GREEK[0].replace("[[LSAMT_A]]", "€[[LSAMT_A]]"), MASKED_GREEK[1]],
    [MASKED_GREEK[0].replace("[[LSAMT_A]]", "[[LSAMT_A]]0"), MASKED_GREEK[1]],
    [MASKED_GREEK[0].replace("[[LSAMT_B]]", "TEMP").replace("[[LSAMT_C]]", "[[LSAMT_B]]").replace("TEMP", "[[LSAMT_C]]"), MASKED_GREEK[1]],
    # Actual second response from artifact 15513320799: split the first entry.
    ["The receipt shows €12.50 for ...", "The separate transfer is 5,000 sats, not 500 sats."],
])
def test_amount_marker_corruption_rejects_recovery(monkeypatch, bad):
    source = segments(SOURCE)
    before = deepcopy(source)
    calls = install(monkeypatch, [SOURCE, bad])
    with pytest.raises(ai.EnhancementError, match="protected financial amount markers"):
        ai.translate_segments(source, "el", "en")
    assert source == before and len(calls) == 2


@pytest.mark.parametrize("text,expected", [
    ("A charge of -€1,234.50, another of +$5.25.", ["-€1234,50", "+$5,25"]),
    ("Transfer 5 000 sats and 0.125 sats.", ["5000 sats", "0,125 sats"]),
    ("Use £12.50 at 08:30 for 2 items.", ["£12,50"]),
])
def test_amount_ledger_localizes_only_explicit_financial_values(text, expected):
    masked, ledger = ai._protect_financial_amounts([text], [True], "en", "el")
    assert [amount for _, amount in ledger[0]] == expected
    assert ai._translation_number_signature(text, "en") == ai._translation_number_signature(
        ai._restore_financial_amounts(masked, ledger)[0], "el")


@pytest.mark.parametrize("texts,whole,source,target", [
    (["Use 08:30 and 2 items."], [True], "en", "el"),
    (["Use €5,00.000."], [True], "en", "el"),
    (["Use €12.50 LSAMT_A."], [True], "en", "el"),
    (["Use €12.50."], [False], "en", "el"),
    (["Use €12.50."], [True], None, "el"),
    (["€12.50 " * 27], [True], "en", "el"),
])
def test_unsafe_or_ineligible_amounts_do_not_change_retry_input(texts, whole, source, target):
    assert ai._protect_financial_amounts(texts, whole, source, target) is None


def test_amount_mask_does_not_expand_source_budget(monkeypatch):
    monkeypatch.setattr(ai, "MAX_JSON_TRANSLATION_INPUT_BYTES", 10)
    assert ai._protect_financial_amounts(["Use €12.50."], [True], "en", "el") is None


def test_localized_copy_in_one_entry_cannot_hide_behind_translated_second_entry(monkeypatch):
    calls = install(monkeypatch, [SOURCE, [MASKED_SOURCE[0], MASKED_GREEK[1]]])
    with pytest.raises(ai.EnhancementError, match="original text unchanged"):
        ai.translate_segments(segments(SOURCE), "el", "en")
    assert len(calls) == 2
