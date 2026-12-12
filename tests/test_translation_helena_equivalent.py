"""Retained Marian name forms must remain distinguishable, not exempt from checks."""
from copy import deepcopy

import pytest
import enhancements as ai


def segments(*texts):
    return [{"start": i, "end": i + 1, "speaker": "Speaker 2", "text": text}
            for i, text in enumerate(texts)]


def test_retained_native_distinct_english_equivalents():
    # Native Marian artifact 16600560099, dev-el-en-people-and-roles.
    source = [
        {"start": 0.5, "end": 5.0, "speaker": "Speaker 2", "text":
         "Ο Νίκος έστειλε το κείμενο στην Ελένη, όχι στην Έλενα."},
        {"start": 5.0, "end": 10.5, "speaker": "Speaker 2", "text":
         "Η Ελένη είναι η μεταφράστρια. Ο Νίκος κάνει την ηχογράφηση και η Έλενα ελέγχει τους υπότιτλους."},
    ]
    result = [
        {**source[0], "text": "Nikos sent the text to Helen, not Helena."},
        {**source[1], "text": "Helen is the translator; Nikos does the recording and Helena controls the subtitles."},
    ]
    before = deepcopy((source, result))
    assert ai._translation_result(source, result, "el", "en") == result
    assert (source, result) == before


@pytest.mark.parametrize("left,right", [("Helen", "Helena"), ("Eleni", "Helena"), ("Helen", "Elena"), ("Eleni", "Elena")])
def test_distinct_complete_names_across_segments(left, right):
    source = segments("Η Ελένη έστειλε το κείμενο.", "Η Έλενα έλεγξε τους υπότιτλους.")
    result = segments(f"{left} sent the text.", f"{right} checked the subtitles.")
    assert ai._translation_result(source, result, "el", "en") == result


@pytest.mark.parametrize("name", ["Helen", "Helena", "Eleni", "Elena"])
def test_same_name_for_two_people_is_rejected(name):
    source = segments("Η Ελένη μίλησε στην Έλενα.")
    with pytest.raises(ai.EnhancementError, match="collapsed distinct Greek personal names"):
        ai._translation_result(source, segments(f"{name} spoke to {name}."), "el", "en")


@pytest.mark.parametrize("left,right", [("Helena", "Helen"), ("Helena", "Helena"), ("Helen", "Helen")])
def test_cross_segment_identity_substitution_is_rejected(left, right):
    source = segments("Η Ελένη έστειλε το κείμενο.", "Η Έλενα έλεγξε τους υπότιτλους.")
    with pytest.raises(ai.EnhancementError, match="changed the identity"):
        ai._translation_result(source, segments(f"{left} sent the text.", f"{right} checked the subtitles."), "el", "en")


@pytest.mark.parametrize("greek,peer", [("Ελένη", "Helena"), ("Ελένη", "Elena"), ("Έλενα", "Helen"), ("Έλενα", "Eleni")])
def test_unintroduced_peer_is_rejected(greek, peer):
    source = segments(f"Η {greek} έστειλε το κείμενο.")
    with pytest.raises(ai.EnhancementError, match="substituted a different Greek personal name"):
        ai._translation_result(source, segments(f"{peer} sent the text."), "el", "en")


def test_explicit_latin_peer_in_source_is_not_unintroduced():
    source = segments("Στο σημείωμα αναφερόταν: Helena.", "Η Ελένη και η φίλη της έλεγξαν το κείμενο.")
    result = segments("The note mentioned Helena.", "Helen and her friend Helena checked the text.")
    assert ai._translation_result(source, result, "el", "en") == result


@pytest.mark.parametrize("name", ["Helen", "Helena"])
def test_english_article_before_equivalent_is_rejected(name):
    greek = "Ελένη" if name == "Helen" else "Έλενα"
    with pytest.raises(ai.EnhancementError, match="personal-name article"):
        ai._translation_result(segments(f"Η {greek} έστειλε το κείμενο."),
                               segments(f"The {name} sent the text."), "el", "en")


def test_raw_shared_prefix_does_not_escape_guard_with_english_equivalent():
    with pytest.raises(ai.EnhancementError, match="shortened distinct Greek personal names"):
        ai._translation_result(segments("Η Ελένη μίλησε στην Έλενα."),
                               segments("Ele spoke to Helena."), "el", "en")


def test_equivalent_cannot_duplicate_protected_marker():
    with pytest.raises(ai.EnhancementError, match="protected personal-name markers"):
        ai._restore_protected_greek_names(["[[LSNAME_A]] and Helena"], [[("[[LSNAME_A]]", "Elena")]])
