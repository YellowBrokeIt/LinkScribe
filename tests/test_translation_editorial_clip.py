"""Actual fcdf216 response (artifact 15998461318), synthetic recovery controls.

The raw response reported done_reason=stop, not length. These tests demonstrate
routing and admission, not fresh model inference or semantic approval.
"""
from copy import deepcopy

import enhancements as ai
import pytest
from test_translation_near_copy import install, segments, SOURCE, GREEK

ACTUAL = 'Στο αρχικό μέρος της συνέντευξης της κοινωνικής αρχείου, η Μαρία έλεγε 17 αναγραφείς συνεντεύξεις. Μόνο 3 ομιλητές έχουν συμφωνήσει να εκτυπωθούν δημόσια; τα άλλα αναγραφείς ήταν ακόμα προσωπικά. Από τον Μαρία έγραψε τον αριθμό 42 σε ένα κίτρινο ετικέτα για να ταυτοποιηθεί η συστοιχία, όχι για να αριθμήσει τις συνεντεύξεις. Το ομάδα συμφωνήθηκε ότι η ακριβής απομακρύνεια μιας ατομικής ακροφυσίας δεν πρέπει να αντιμετωπιστεί ως άδεια για να δημοσιοποιηθεί.\n\nΝίκος φέρνει τα μικρόφωνα της Τρίτης και ελέγχει τα καλώδια πριν ξεκινήσει η εγγραφή. Εκτυπώνει τα αρχικά αρχεία στο τοπικό αρχείο, αλλά δεν τα διαγράφει από το μικρόφωνο. Η Ελένη του ζήτησε να διατηρήσει τα αρχικά όνομα αρχείου γιατί πολλοί ομιλητές αναφέρθηκαν σε αυτά τα όνο... (καταλήξεις έχουν ανακαλυφθεί στον καθορισμό του αρχείου)\n\nΣτο τέλος, η Ελένη ζήτησε να προσθέσει ένα νέο τίτλο χωρίς να αντικαταστήσει τον παλαιό τον τίτλο.'


def test_actual_clipped_response_uses_single_bounded_recovery(monkeypatch):
    source = segments(SOURCE)
    before = deepcopy(source)
    calls = install(monkeypatch, [[ACTUAL], GREEK.split("\n\n")])
    assert ai.translate_segments(source, "el", "en") == segments(GREEK)
    assert source == before and len(calls) == 2
    retry = calls[1]
    assert retry["messages"][1]["content"] == SOURCE
    assert "Μην κόβεις λέξεις" in retry["messages"][0]["content"]
    assert retry["response_schema"]["properties"]["translations"]["minItems"] == 2
    assert retry["response_schema"]["properties"]["translations"]["maxItems"] == 2


def test_repeated_clip_is_not_saved(monkeypatch):
    bad = GREEK.split("\n\n")
    bad[1] = bad[1].replace("ονόματα των αρχείων", "ονό... (σημείωση μοντέλου)")
    calls = install(monkeypatch, [[ACTUAL], bad])
    source = segments(SOURCE)
    before = deepcopy(source)
    with pytest.raises(ai.EnhancementError, match="clipped passage"):
        ai.translate_segments(source, "el", "en")
    assert source == before and len(calls) == 2


def test_retry_budget_not_reset_for_later_batch(monkeypatch):
    calls = install(monkeypatch, [[ACTUAL], GREEK.split("\n\n"), [ACTUAL]])
    with pytest.raises(ai.EnhancementError, match="clipped passage"):
        ai.translate_segments(segments(SOURCE, SOURCE), "el", "en")
    assert len(calls) == 3


def test_reverse_direction_single_entry(monkeypatch):
    before = "Η Άννα αποθήκευσε τα έγγραφα στο αρχείο."
    bad = "Anna saved the docu… (rest omitted)."
    good = "Anna saved the documents in the archive."
    calls = install(monkeypatch, [[bad], [good]])
    assert ai.translate_segments(segments(before), "en", "el") == segments(good)
    assert len(calls) == 2 and "Do not clip" in calls[1]["messages"][0]["content"]


def test_final_admission_covers_non_json_backend():
    with pytest.raises(ai.EnhancementError, match="clipped passage"):
        ai._translation_result(segments(SOURCE), segments(ACTUAL), "en", "el")


@pytest.mark.parametrize("before,after,source,target,expected", [
    ("He saved the file.", "Έσωσε το αρ... (παράλειψη).", "en", "el", True),
    ("Έσωσε το αρχείο.", "He saved the fi… (omitted).", "el", "en", True),
    ("He said... (pause)", "Είπε... (παύση)", "en", "el", False),
    ("He said — (inaudible).", "Είπε… (ακατάληπτο).", "en", "el", False),
    ("He saved the file.", "Έσωσε το αρχείο…", "en", "el", False),
    ("He saved the file.", "Έσωσε το αρχείο (τοπικά).", "en", "el", False),
    ("The value is 4.", "Η τιμή είναι 4... (παύση).", "en", "el", False),
    ("Il a enregistré le fichier.", "He saved the fi... (omitted)", "fr", "en", False),
])
def test_conservative_shape_controls(before, after, source, target, expected):
    assert ai._editorial_translation_clip([before], [after], source, target) is expected
