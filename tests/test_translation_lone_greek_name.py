"""Observed lone-name substitution; synthetic corrections are not inference evidence."""
from copy import deepcopy

import pytest
import enhancements as ai


def segments(*texts):
    return [{"start": i, "end": i + 1, "text": text} for i, text in enumerate(texts)]


@pytest.mark.parametrize("before,after", [
    ("Το μπλε βιβλίο με τη σκισμένη γωνία ανήκε στην Ελένη.",
     "The blue book with the torn corner belonged to Elena."),
    ("Η καταχώριση B-19 θα έμενε πρόχειρη μέχρι να την εγκρίνει η Ελένη.",
     "The entry B-19 would remain provisional until Elena approved it."),
    ("Η Έλενα θα εγκρίνει την καταχώριση.", "Eleni will approve the entry."),
])
def test_lone_substitution_rejected(before, after):
    source = segments(before)
    unchanged = deepcopy(source)
    with pytest.raises(ai.EnhancementError, match="substituted a different Greek personal name"):
        ai._translation_result(source, segments(after), "el", "en")
    assert source == unchanged


@pytest.mark.parametrize("after", ["The book belonged to Eleni.", "The book belonged to Helen.",
                                   "The book belonged to her."])
def test_correct_or_pronominal_name_not_rejected(after):
    source = segments("Το βιβλίο ανήκε στην Ελένη.")
    target = segments(after)
    assert ai._translation_result(source, target, "el", "en") == target


@pytest.mark.parametrize("peer", ["Έλενα", "Έλενας", "Elena"])
def test_unmarked_peer_anywhere_disables_lone_check(peer):
    source = segments(f"Στο σημείωμα αναφερόταν: {peer}.", "Η Ελένη έστειλε το κείμενο.")
    assert ai._unambiguous_greek_name_pairs("\n".join(item["text"] for item in source)) == []


def test_both_names_remain_subject_to_existing_pair_guard():
    source = segments("Η Ελένη έστειλε το κείμενο.", "Η Έλενα το έλεγξε.")
    with pytest.raises(ai.EnhancementError, match="changed the identity of a distinct Greek personal name"):
        ai._translation_result(source, segments("Elena sent the text.", "Elena checked it."), "el", "en")


def test_only_relevant_request_gets_name_hint(monkeypatch):
    for key in ("LINKSCRIBE_TRANSLATION_MODEL", "LINKSCRIBE_TRANSLATION_BACKEND",
                "LINKSCRIBE_OLLAMA_MODEL", "LINKSCRIBE_OLLAMA_RETAIN_MODELS"):
        monkeypatch.delenv(key, raising=False)
    calls = []
    def respond(payload):
        calls.append(deepcopy(payload))
        return {"translations": ["The book belonged to Eleni."]}
    monkeypatch.setattr(ai, "_ollama", respond)
    source = segments("Το βιβλίο ανήκε στην Ελένη.")
    assert ai.translate_segments(source, "en", "el") == segments("The book belonged to Eleni.")
    assert len(calls) == 1
    assert "do not substitute Elena" in calls[0]["messages"][0]["content"]
    for unrelated in (segments("Το αρχείο αποθηκεύτηκε."), segments("Ελένη έστειλε το κείμενο."),
                      segments("Η Ελένη και η Έλενα έστειλαν το κείμενο.")):
        assert "do not substitute" not in ai._translation_context_guidance(unrelated, "el", "en")
    assert "do not substitute" not in ai._translation_context_guidance(source, "el", "el")
