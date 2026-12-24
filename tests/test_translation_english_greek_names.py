"""Per-entry identity regression from actual QA 47627558797, artifact 15979097782."""
from copy import deepcopy

import enhancements as ai
import pytest


def segments(*texts):
    return [{"start": i, "end": i + 1, "text": text, "speaker": "Speaker 1"}
            for i, text in enumerate(texts)]


SOURCE = segments(
    "Anna will publish the video only if Giannis approves the text.",
    "If Giannis does not answer by Friday, Anna will wait until Monday.",
)
OBSERVED = segments(
    "Anna θα δημοσιοποιήσει το βίντεο μόνο αν το κείμενο προσήκει το Αντώνιο.",
    "Αν ο Γιάννης δεν απαντήσει μέχρι Παρασκευή, η Αννα θα μείνει περίμενον μέχρι Δευτέρα.",
)
CORRECTED = segments(
    "Η Άννα θα δημοσιεύσει το βίντεο μόνο αν ο Γιάννης εγκρίνει το κείμενο.",
    "Αν ο Γιάννης δεν απαντήσει μέχρι την Παρασκευή, η Άννα θα περιμένει μέχρι τη Δευτέρα.",
)


def test_actual_substitution_is_rejected_even_with_correct_later_name():
    original = deepcopy(SOURCE)
    with pytest.raises(ai.EnhancementError, match="different personal name in a Greek entry"):
        ai._translation_result(SOURCE, OBSERVED, "en", "el")
    assert SOURCE == original


@pytest.mark.parametrize("before,after", [
    ("Yannis called the office.", "Ο Αντώνης τηλεφώνησε στο γραφείο."),
    ("I spoke to Ioannis.", "Μίλησα με τον Αντώνιο."),
    ("Antonios signed the letter.", "Ο Γιάννης υπέγραψε την επιστολή."),
    ("Antonis answered the question.", "Ο Ιωάννης απάντησε στην ερώτηση."),
])
def test_distinct_peer_forms_rejected(before, after):
    with pytest.raises(ai.EnhancementError, match="different personal name"):
        ai._translation_result(segments(before), segments(after), "en", "el")


@pytest.mark.parametrize("before,after", [
    ("I spoke to Giannis.", "Μίλησα με τον Γιάννη."),
    ("I spoke to Ioannis.", "Μίλησα με τον Ιωάννη."),
    ("Antonios signed the letter.", "Ο Αντώνιος υπέγραψε την επιστολή."),
    ("Antonis called the office.", "Τηλεφώνησε στο γραφείο."),
    ("Giannis called Antonios.", "Ο Γιάννης τηλεφώνησε στον Αντώνιο."),
    ("I spoke to Anthony about Giannis.", "Μίλησα στον Αντώνη για τον Γιάννη."),
    ("Anna called the office.", "Η Άννα τηλεφώνησε στο γραφείο."),
])
def test_valid_or_ambiguous_names_remain_allowed(before, after):
    assert ai._translation_result(segments(before), segments(after), "en", "el") == segments(after)


def test_source_peer_in_another_entry_is_ambiguous():
    ai._check_translation_english_greek_names(
        segments("Giannis called.", "Anthony was at the office."),
        segments("Ο Αντώνης τηλεφώνησε.", "Ήταν στο γραφείο."), "en", "el")


def test_real_pipeline_rejects_recorded_reply_and_preserves_input(monkeypatch):
    monkeypatch.delenv("LINKSCRIBE_TRANSLATION_BACKEND", raising=False)
    calls = []
    def respond(payload):
        calls.append(deepcopy(payload))
        return {"translations": [s["text"] for s in OBSERVED]}
    monkeypatch.setattr(ai, "_ollama", respond)
    original = deepcopy(SOURCE)
    with pytest.raises(ai.EnhancementError, match="different personal name"):
        ai.translate_segments(SOURCE, "el", "en")
    assert SOURCE == original and len(calls) == 1
    assert "Giannis = Γιάννης / Ιωάννης" in calls[0]["messages"][0]["content"]
    assert "each individual entry" in calls[0]["messages"][0]["content"]


def test_corrected_reply_is_synthetic_and_passes(monkeypatch):
    monkeypatch.delenv("LINKSCRIBE_TRANSLATION_BACKEND", raising=False)
    monkeypatch.setattr(ai, "_ollama", lambda payload: {"translations": [s["text"] for s in CORRECTED]})
    assert ai.translate_segments(SOURCE, "el", "en") == CORRECTED


def test_name_guidance_is_source_and_direction_scoped():
    assert "Giannis = Γιάννης / Ιωάννης" in ai._translation_context_guidance(SOURCE, "en", "el")
    assert "personal names in each individual entry" not in ai._translation_context_guidance(segments("The meeting ended."), "en", "el")
    assert ai._translation_context_guidance(SOURCE, "en", "en") == ""
