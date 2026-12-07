"""Recorded interview substitutions from b8a3512 (artifact 15987763999).

The retained model responses are evidence of failure; successful alternatives
in these tests are synthetic and do not certify language quality.
"""
from copy import deepcopy

import enhancements as ai
import pytest
from test_translation_near_copy import install, segments, GREEK, SOURCE

OMITTED = 'Στην αρχή της συνεδρίασης του κοινού αρχείου, Μαρία έλεγε 17 αναγραφείσες επιστολές. Μόνο 3 ομιλητές έχουν συμφωνήσει να δημοσιοποιηθούν; τα άλλα επιστολές ήταν ακόμα προσωπικές. Εγράφει τον αριθμό 42 σε ένα κίτρινο ετικέτα για να τονίσει το συγκρότημα αποθήκευσης, όχι για να αριθμήσει τις επιστολές. Το ομάδα συμφωνήθηκε ότι η ακριβής απομακρύνεια μιας ατομικής ημέρας δεν πρέπει να αντιληφθεί ως άδεια για δημοσίευση.'
RETRY = ['Στο αρχικό μέρος της συνεδρίασης του κοινού αρχείου, η Μαρία έλεγε 17 αποδεδειγμένες επισκέψεις. Μόνο 3 ομιλητές έχουν συμφωνήσει να δημοσιοποιήσουν; τα άλλα εγγραφές ήταν ακόμα προσωπικά. Εγράφει τον αριθμό 42 σε ένα κίτρινο ετικέτα για να ταυτοποιηθεί η συστατική θηκή, όχι για να απαριθμήσει τις επισκέψεις. Το ομάδα συμφωνήθηκε ότι η ακρασία μιας προσωπικής ομάδας δεν πρέπει να αντιστοιχίζεται σε άδεια για δημοσίευση.', 'Νίκος φέρνει τα μικρόφωνα της Τρίτης και ελέγχει τα καλώδια πριν ξεκινήσει η εγγραφή. Εξηγήσει τα αρχικά αρχεία στο τοπικό αρχείο, αλλά δεν τα διαγράφει από το μικρόφωνο. Η Ελένι έχει ζητήσει από τον Νίκο να διατηρήσει τα αρχικά όνομα αρχείου γιατί πολλοί ομιλητές αναφέρθηκαν σε αυτά τα όνοα στα γραπτά τους. Ένα νέο τίτλο μπορεί να προστεθεί από τον ίδιο χωρίς να αντικαταστήσει το παλιό.']



def test_actual_retry_paragraph_rejects_conflict_even_with_interview_elsewhere():
    # The complete actual translation contains συνέντευξη in a later paragraph.
    # Append a synthetic correct paragraph to reproduce that masking condition.
    source = segments(SOURCE + "\n\nThe next interview was private.")
    result = segments("\n\n".join(RETRY) + "\n\nΗ επόμενη συνέντευξη ήταν ιδιωτική.")
    snapshots = deepcopy((source, result))
    with pytest.raises(ai.EnhancementError, match="changed an interview"):
        ai._translation_result(source, result, "en", "el")
    assert (source, result) == snapshots


def test_actual_recovery_rejects_visits_without_further_inference(monkeypatch):
    # Actual first request omitted the second paragraph; the actual one allowed
    # retry restored it but substituted visits for recorded interviews.
    # Keep the historical one-entry request exact, with a second separately
    # timed source segment waiting. Long bilingual segments now use separate
    # paragraph entries, covered by test_long_translation_paragraph_entries.
    source = segments(SOURCE, SOURCE)
    assert next(ai._translation_fragments(source[0]["text"], ai.MAX_JSON_TRANSLATION_INPUT_BYTES)).strip() == SOURCE
    original = deepcopy(source)
    calls = install(monkeypatch, [[OMITTED], RETRY])
    with pytest.raises(ai.EnhancementError, match="changed an interview"):
        ai.translate_segments(source, "el", "en")
    assert source == original and len(calls) == 2
    assert "Interview-object distinction" in calls[0]["messages"][0]["content"]
    assert "Interview-object distinction" in calls[1]["messages"][0]["content"]


def test_synthetic_corrected_recovery_preserves_structure(monkeypatch):
    source = segments(SOURCE)
    calls = install(monkeypatch, [[OMITTED], GREEK.split("\n\n")])
    assert ai.translate_segments(source, "el", "en") == segments(GREEK)
    assert len(calls) == 2


@pytest.mark.parametrize("source,target,before,after", [
    ("en", "el", "The interview was recorded.", "Η επίσκεψη ηχογραφήθηκε."),
    ("en", "el", "The interviews were recorded.", "Οι επιστολές καταγράφηκαν."),
    ("el", "en", "Η συνέντευξη ηχογραφήθηκε.", "The visit was recorded."),
    ("el", "en", "Οι συνεντεύξεις ήταν ιδιωτικές.", "The letters were private."),
    ("en", "el", "The interview was recorded.\n\nThe other recording was private.",
     "Η επίσκεψη καταγράφηκε.\n\nΗ άλλη συνέντευξη ήταν ιδιωτική."),
    ("el", "en", "Η συνέντευξη ηχογραφήθηκε.\r\n \r\nΤο άλλο αρχείο ήταν ιδιωτικό.",
     "The letter was recorded.\n\nThe other interview was private."),
])
def test_explicit_object_substitution(source, target, before, after):
    with pytest.raises(ai.EnhancementError, match="changed an interview"):
        ai._translation_result(segments(before), segments(after), source, target)


@pytest.mark.parametrize("source,target,before,after", [
    ("en", "el", "The interview was recorded.", "Η συνέντευξη ηχογραφήθηκε."),
    ("en", "el", "The recorded interviews were private.", "Οι ηχογραφημένες συνεντεύξεις ήταν ιδιωτικές."),
    ("el", "en", "Η ηχογραφημένη συνέντευξη ήταν ιδιωτική.", "The recorded interview was private."),
    ("en", "el", "The interview and the letters were archived.", "Οι επιστολές και η συνέντευξη αρχειοθετήθηκαν."),
    ("el", "en", "Η συνέντευξη και η επίσκεψη ήταν ιδιωτικές.", "The interview and the visit were private."),
    ("en", "el", "The interview was recorded.", "Η συνομιλία ηχογραφήθηκε."),
    ("en", "el", "The interview was recorded.\n\nThe visit was not recorded.",
     "Η συνέντευξη ηχογραφήθηκε.\n\nΗ επίσκεψη δεν ηχογραφήθηκε."),
    ("en", "el", "The interview was recorded.\n\nThe file was saved.",
     "Η συνέντευξη ηχογραφήθηκε και το αρχείο αποθηκεύτηκε.\n\nΑυτό είναι το αρχείο."),
    ("en", "el", "The letter was saved.", "Η επιστολή αποθηκεύτηκε."),
    ("fr", "en", "La lettre est arrivée.", "The letter arrived."),
])
def test_nonconflicting_or_ambiguous_context(source, target, before, after):
    result = segments(after)
    assert ai._translation_result(segments(before), result, source, target) == result


def test_request_local_interview_glossary():
    for source, target, text in [("en", "el", "The recorded interviews were private."),
                                  ("el", "en", "Οι συνεντεύξεις ήταν ιδιωτικές.")]:
        assert "Interview-object distinction" in ai._translation_context_guidance(segments(text), source, target)
    assert "Interview-object distinction" not in ai._translation_context_guidance(segments("The letters were private."), "en", "el")
