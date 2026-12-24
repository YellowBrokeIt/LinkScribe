"""Reject two observed Greek-to-English personal-name corruptions."""
from copy import deepcopy

import pytest

import enhancements as ai


def _translate(monkeypatch, segments, replies):
    for key in ("LINKSCRIBE_TRANSLATION_BACKEND", "LINKSCRIBE_TRANSLATION_MODEL",
                "LINKSCRIBE_OLLAMA_MODEL", "LINKSCRIBE_OLLAMA_RETAIN_MODELS"):
        monkeypatch.delenv(key, raising=False)
    calls = []

    def respond(payload):
        calls.append(deepcopy(payload))
        return {"translations": list(replies)}

    monkeypatch.setattr(ai, "_ollama", respond)
    before = deepcopy(segments)
    result = ai.translate_segments(segments, "en", "el")
    assert segments == before
    assert len(calls) == 1
    return calls[0], result


def test_greek_article_name_context_gets_english_guidance(monkeypatch):
    source = [{
        "start": 0.5, "end": 5.0,
        "text": "Ο Νίκος έστειλε το κείμενο στην Ελένη, όχι στην Έλενα.",
        "speaker": "Speaker 2",
    }]
    request, result = _translate(
        monkeypatch, source, ["Nikos sent the text to Eleni, not to Elena."]
    )
    system = request["messages"][0]["content"]
    assert "Greek personal-name article" in system
    assert "normally are not translated as English 'the'" in system
    assert "do not shorten one to a shared prefix of another" in system
    assert result[0]["text"] == "Nikos sent the text to Eleni, not to Elena."


def test_english_article_before_greek_personal_name_is_rejected():
    source = [{"start": 0, "end": 4, "text": "Ο Νίκος έχει 2 βιβλία για το Bitcoin."}]
    target = [{"start": 0, "end": 4, "text": "The Nikos has 2 books for Bitcoin."}]
    with pytest.raises(ai.EnhancementError, match="Greek personal-name article as English 'the'"):
        ai._translation_result(source, target, "el", "en")


def test_shared_prefix_shortening_between_two_names_is_rejected():
    source = [{
        "start": 0, "end": 5,
        "text": "Ο Νίκος έστειλε το κείμενο στην Ελένη, όχι στην Έλενα.",
    }]
    target = [{
        "start": 0, "end": 5,
        "text": "Nikos sent the text to Ele, not to Elena.",
    }]
    with pytest.raises(ai.EnhancementError, match="shortened distinct Greek personal names"):
        ai._translation_result(source, target, "el", "en")


def test_distinct_names_collapsed_to_one_complete_name_are_rejected():
    # Exact output retained from the real Qwen 3 4B run 46362631001.
    source = [
        {"start": 0.5, "end": 5.0,
         "text": "Ο Νίκος έστειλε το κείμενο στην Ελένη, όχι στην Έλενα."},
        {"start": 5.0, "end": 10.5,
         "text": "Η Ελένη είναι η μεταφράστρια. Ο Νίκος κάνει την ηχογράφηση και η Έλενα ελέγχει τους υπότιτλους."},
    ]
    target = [
        {"start": 0.5, "end": 5.0,
         "text": "Nick sent the text to Elena, not to Elena."},
        {"start": 5.0, "end": 10.5,
         "text": "Elena is the translator. Nick does the audio recording and Elena checks the subtitles."},
    ]
    with pytest.raises(ai.EnhancementError, match="collapsed distinct Greek personal names"):
        ai._translation_result(source, target, "el", "en")


def test_distinct_names_mapped_to_one_peer_form_across_segments_are_rejected():
    source = [
        {"start": 0, "end": 2, "text": "Η Ελένη έστειλε το κείμενο."},
        {"start": 2, "end": 4, "text": "Η Έλενα έλεγξε τους υπότιτλους."},
    ]
    target = [
        {"start": 0, "end": 2, "text": "Elena sent the text."},
        {"start": 2, "end": 4, "text": "Elena checked the subtitles."},
    ]
    with pytest.raises(ai.EnhancementError, match="changed the identity of a distinct Greek personal name"):
        ai._translation_result(source, target, "el", "en")


def test_complete_distinct_transliterations_are_accepted():
    source = [{
        "start": 0, "end": 5,
        "text": "Ο Νίκος έστειλε το κείμενο στην Ελένη, όχι στην Έλενα.",
    }]
    target = [{
        "start": 0, "end": 5,
        "text": "Nikos sent the text to Eleni, not to Elena.",
    }]
    assert ai._translation_result(source, target, "el", "en") == target


def test_full_english_equivalent_is_not_rejected_as_a_prefix():
    source = [{
        "start": 0, "end": 5,
        "text": "Ο Νίκος έστειλε το κείμενο στην Ελένη, όχι στην Έλενα.",
    }]
    target = [{
        "start": 0, "end": 5,
        "text": "Nikos sent the text to Helen, not to Elena.",
    }]
    assert ai._translation_result(source, target, "el", "en") == target


def test_common_noun_after_neuter_article_gets_no_name_guidance(monkeypatch):
    source = [{"start": 0, "end": 3, "text": "Το αρχείο αποθηκεύτηκε χθες."}]
    request, result = _translate(monkeypatch, source, ["The file was saved yesterday."])
    assert "Greek personal-name article" not in request["messages"][0]["content"]
    assert result[0]["text"] == "The file was saved yesterday."


def test_unmarked_greek_name_is_outside_the_narrow_guard():
    source = [{"start": 0, "end": 3, "text": "Νίκος έστειλε το κείμενο."}]
    target = [{"start": 0, "end": 3, "text": "The Nikos sent the text."}]
    assert ai._translation_result(source, target, "el", "en") == target


def test_single_name_prefix_is_outside_the_narrow_guard():
    source = [{"start": 0, "end": 3, "text": "Ο Νίκος έστειλε το κείμενο."}]
    target = [{"start": 0, "end": 3, "text": "Nik sent the text."}]
    assert ai._translation_result(source, target, "el", "en") == target

def test_shared_prefix_shortening_is_rejected_across_source_segments():
    source = [
        {"start": 0, "end": 2, "text": "Η Ελένη έστειλε το κείμενο."},
        {"start": 2, "end": 4, "text": "Η Έλενα έλεγξε τους υπότιτλους."},
    ]
    target = [
        {"start": 0, "end": 2, "text": "Ele sent the text."},
        {"start": 2, "end": 4, "text": "Elena checked the subtitles."},
    ]
    with pytest.raises(ai.EnhancementError, match="shortened distinct Greek personal names"):
        ai._translation_result(source, target, "el", "en")


def test_complete_distinct_names_across_source_segments_are_accepted():
    source = [
        {"start": 0, "end": 2, "text": "Η Ελένη έστειλε το κείμενο."},
        {"start": 2, "end": 4, "text": "Η Έλενα έλεγξε τους υπότιτλους."},
    ]
    target = [
        {"start": 0, "end": 2, "text": "Eleni sent the text."},
        {"start": 2, "end": 4, "text": "Elena checked the subtitles."},
    ]
    assert ai._translation_result(source, target, "el", "en") == target



def test_distinct_names_swapped_across_segments_are_rejected():
    source = [
        {"start": 0, "end": 2, "text": "Η Ελένη έστειλε το κείμενο."},
        {"start": 2, "end": 4, "text": "Η Έλενα έλεγξε τους υπότιτλους."},
    ]
    target = [
        {"start": 0, "end": 2, "text": "Elena sent the text."},
        {"start": 2, "end": 4, "text": "Eleni checked the subtitles."},
    ]
    with pytest.raises(ai.EnhancementError, match="changed the identity of a distinct Greek personal name"):
        ai._translation_result(source, target, "el", "en")


def test_a_distinct_name_may_be_replaced_by_a_pronoun_without_false_collision():
    source = [
        {"start": 0, "end": 2, "text": "Η Ελένη έστειλε το κείμενο."},
        {"start": 2, "end": 4, "text": "Η Έλενα έλεγξε τους υπότιτλους."},
    ]
    target = [
        {"start": 0, "end": 2, "text": "She sent the text."},
        {"start": 2, "end": 4, "text": "Elena checked the subtitles."},
    ]
    assert ai._translation_result(source, target, "el", "en") == target
