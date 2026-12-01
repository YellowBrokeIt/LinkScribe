"""Source-derived reference-code and numeric prompt regressions; no inference."""
from copy import deepcopy
import json

import pytest
import enhancements as ai


@pytest.fixture(autouse=True)
def clean_settings(monkeypatch):
    for key in ("LINKSCRIBE_TRANSLATION_MODEL", "LINKSCRIBE_TRANSLATION_BACKEND",
                "LINKSCRIBE_OLLAMA_MODEL", "LINKSCRIBE_OLLAMA_RETAIN_MODELS"):
        monkeypatch.delenv(key, raising=False)


def run(monkeypatch, texts, replies, source="en", target="el"):
    segments = [{"start": i, "end": i + 1, "text": text, "speaker": "Speaker 1"}
                for i, text in enumerate(texts)]
    before = deepcopy(segments)
    calls = []

    def reply(payload):
        calls.append(deepcopy(payload))
        return {"translations": replies}

    monkeypatch.setattr(ai, "_ollama", reply)
    try:
        result = ai.translate_segments(segments, target, source)
    finally:
        assert segments == before
    assert len(calls) == 1
    assert result == [{**item, "text": text} for item, text in zip(before, replies)]
    user = calls[0]["messages"][1]["content"]
    assert [item["text"] for item in json.loads(user.split("JSON input: ", 1)[1])] == texts
    return calls[0]["messages"][0]["content"]


@pytest.mark.parametrize("before,after", [
    ("Keep B-19 private.", "Κρατήστε το C-19 ιδιωτικό."),
    ("Keep B-019 private.", "Κρατήστε το B-19 ιδιωτικό."),
    ("Keep B-19 private.", "Κρατήστε το B19 ιδιωτικό."),
    ("Keep B-19 private.", "Κρατήστε το Β-19 ιδιωτικό."),
    ("Keep B-19 and LA-27 private.", "Κρατήστε τα LA-19 και B-27 ιδιωτικά."),
    ("Keep B-19 and C-19 private.", "Κρατήστε το B-19 και B-19 ιδιωτικά."),
])
def test_same_numeric_values_do_not_hide_reference_code_corruption(monkeypatch, before, after):
    with pytest.raises(ai.EnhancementError, match="reference code"):
        run(monkeypatch, [before], [after])


def test_codes_cannot_move_across_segment_boundaries(monkeypatch):
    with pytest.raises(ai.EnhancementError, match="reference code"):
        run(monkeypatch, ["Keep B-19 private.", "Publish C-19."],
            ["Κρατήστε το C-19 ιδιωτικό.", "Δημοσιεύστε το B-19."])


def test_exact_codes_can_reorder_with_clauses(monkeypatch):
    prompt = run(monkeypatch, ["Keep B-019 and LA-27 private."],
                 ["Κρατήστε τα LA-27 και B-019 ιδιωτικά."])
    assert "reference codes" in prompt and "exactly" in prompt


def test_numeric_locale_guidance_for_observed_amount_failure(monkeypatch):
    prompt = run(monkeypatch, ["The separate transfer is 5,000 sats, not 500 sats."],
                 ["Η ξεχωριστή μεταφορά είναι 5000 sats, όχι 500 sats."])
    assert "without thousands separators" in prompt
    assert "decimal comma" in prompt
    assert "reference codes" not in prompt


def test_greek_amount_and_reference_guidance(monkeypatch):
    prompt = run(monkeypatch, ["Το B-19 αναφέρει €8.40, όχι €84.00."],
                 ["B-19 states €8.40, not €84.00."], source="el", target="en")
    assert "decimal point" in prompt and "reference codes" in prompt


def test_retained_malformed_amount_still_rejected(monkeypatch):
    with pytest.raises(ai.EnhancementError, match="numeric value"):
        run(monkeypatch, ["The separate transfer is 5,000 sats, not 500 sats."],
            ["Η απομονωμένη μεταφορά είναι 5,00.000 sats, όχι 500 sats."])


def test_retained_malformed_reference_still_rejected(monkeypatch):
    # The protected retry rejects this earlier; the final numeric guard remains.
    with pytest.raises(ai.EnhancementError, match="numeric value"):
        ai._check_translation_numbers(
            [{"text": "Η καταχώριση B-19 θα έμενε πρόχειρη."}],
            [{"text": "The B-1:9 recording would remain provisional."}], "el", "en")
    with pytest.raises(ai.EnhancementError, match="protected reference markers"):
        run(monkeypatch, ["Η καταχώριση B-19 θα έμενε πρόχειρη."],
            ["The B-1:9 recording would remain provisional."], source="el", target="en")


def test_non_numeric_source_unchanged_prompt(monkeypatch):
    prompt = run(monkeypatch, ["Keep the transcript private."],
                 ["Κρατήστε το απομαγνητοφωνημένο κείμενο ιδιωτικό."])
    assert "without thousands separators" not in prompt and "reference codes" not in prompt


def test_ordinary_ranges_do_not_become_reference_codes(monkeypatch):
    prompt = run(monkeypatch, ["Allow 5-7 days."], ["Επιτρέψτε 5–7 ημέρες."])
    assert "without thousands separators" in prompt and "reference codes" not in prompt
