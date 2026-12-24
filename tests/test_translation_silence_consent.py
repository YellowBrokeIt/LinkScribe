"""Actual omission from c408a1c artifact 16012544134; alternatives synthetic."""
from copy import deepcopy
import pytest
import enhancements as ai
from test_translation_near_copy import SOURCE, GREEK, install, segments

ACTUAL_FIRST = ['Στο αρχικό μέρος της συνέντευξης της κοινωνικής αρχείου, η Μαρία έλεγε 17 αναγραφείς συνεντεύξεις. Μόνο 3 ομιλητές έχουν συμφωνήσει να εκτυπωθούν δημόσια; τα άλλα αναγραφείς ήταν ακόμα προσωπικά. Από τον Μαρία έγραψε τον αριθμό 42 σε ένα κίτρινο ετικέτα για να ταυτοποιηθεί η συστοιχία, όχι για να αριθμήσει τις συνεντεύξεις. Το ομάδα συμφωνήθηκε ότι η ακριβής απομακρύνεια μιας ατομικής ακροφυσίας δεν πρέπει να αντιμετωπιστεί ως άδεια για να δημοσιοποιηθεί.\n\nΝίκος φέρνει τα μικρόφωνα της Τρίτης και ελέγχει τα καλώδια πριν ξεκινήσει η εγγραφή. Εκτυπώνει τα αρχικά αρχεία στο τοπικό αρχείο, αλλά δεν τα διαγράφει από το μικρόφωνο. Η Ελένη του ζήτησε να διατηρήσει τα αρχικά όνομα αρχείου γιατί πολλοί ομιλητές αναφέρθηκαν σε αυτά τα όνο... (καταλήξεις έχουν ανακαλυφθεί στον καθορισμό του αρχείου)\n\nΣτο τέλος, η Ελένη ζήτησε να προσθέσει ένα νέο τίτλο χωρίς να αντικαταστήσει τον παλαιό τον τίτλο.']
ACTUAL_RETRY = ['Στην αρχή της συνέντευξης της κοινωνικής αρχείου, Μαρία έλεγε 17 αναγραφείς συνεντεύξεις. Μόνο 3 ομιλητές έχουν συμφωνήσει να δημοσιοποιηθούν; τα άλλα αναγραφείς ήταν ακόμα προσωπικά. Εγράφει τον αριθμό 42 σε ένα κίτρινο ετικέτα για να αναγνωρίσει το συρματοφορείς, όχι για να απαριθμήσει τις συνεντεύξεις.', 'Νίκος φέρνει τα μικρόφωνα της Τρίτης και ελέγχει τα καλώδια πριν ξεκινήσει η αναγραφή. Εξηγεί τα αρχικά αρχεία στο τοπικό αρχείο, αλλά δεν τα διαγράφει από το μικρόφωνο. Ελένι ζήτησε από τον Νίκο να διατηρήσει τα αρχικά όνομα αρχείου γιατί πολλοί ομιλητές αναφέρθηκαν σε αυτά τα όνο: στα γραπτά τους. Ένα νέο τίτλο μπορεί να προστεθεί από τον ίδιο χωρίς να αντικαταστήσει το παλιό.']

def test_actual_recovery_omits_consent_sentence(monkeypatch):
    calls = install(monkeypatch, [ACTUAL_FIRST, ACTUAL_RETRY])
    with pytest.raises(ai.EnhancementError, match="omitted the silence"):
        ai.translate_segments(segments(SOURCE), "el", "en")
    assert len(calls) == 2


def test_omission_alone_can_use_existing_recovery(monkeypatch):
    source = segments(SOURCE)
    before = deepcopy(source)
    omitted = GREEK.replace("Η ομάδα συμφώνησε ότι η σιωπή ενός ανθρώπου δεν πρέπει ποτέ να θεωρείται άδεια δημοσίευσης.", "").replace(". \n\n", ".\n\n")
    calls = install(monkeypatch, [[omitted], GREEK.split("\n\n")])
    assert ai.translate_segments(source, "el", "en") == segments(GREEK)
    assert source == before and len(calls) == 2
    assert calls[1]["messages"][1]["content"] == SOURCE
    assert all("Silence-consent distinction" in call["messages"][0]["content"] for call in calls)


def test_spent_retry_does_not_repeat(monkeypatch):
    source = "Silence cannot be considered consent."
    bad = "Η συναίνεση είναι απαραίτητη."
    good = "Η σιωπή δεν μπορεί να θεωρηθεί συναίνεση."
    monkeypatch.setattr(ai, "MAX_TRANSLATION_BATCH_ITEMS", 1)
    calls = install(monkeypatch, [[bad], [good], [bad]])
    with pytest.raises(ai.EnhancementError, match="omitted the silence"):
        ai.translate_segments(segments(source, source), "el", "en")
    assert len(calls) == 3


@pytest.mark.parametrize("before,after,source,target,missing", [
    ("Silence must never be treated as permission to publish.", "Δεν δόθηκε άδεια δημοσίευσης.", "en", "el", True),
    ("Silence must never be treated as permission to publish.", "Η απουσία απάντησης δεν συνιστά άδεια.", "en", "el", False),
    ("Silence cannot be considered consent.", "Η συναίνεση δεν επιτρέπεται.", "en", "el", True),
    ("Η σιωπή δεν πρέπει ποτέ να θεωρείται άδεια.", "Permission is required.", "el", "en", True),
    ("Η σιωπή δεν πρέπει ποτέ να θεωρείται άδεια.", "Failure to respond is not permission.", "el", "en", False),
    ("Silence filled the room. Permission was granted.", "Δόθηκε άδεια.", "en", "el", False),
    ("Silence was considered consent.", "Δόθηκε συναίνεση.", "en", "el", False),
    ("Silence is not consent.", "Δόθηκε συναίνεση.", "en", "el", False),
    ("Silence must never be treated as consent.", "Η σιωπή θεωρείται συναίνεση.", "en", "el", False),
    ("Silence must never be treated as consent.", "Δόθηκε συναίνεση.", None, "el", False),
    ("Silence must never be treated as consent.\r\n \r\nThe room is silent.", "Απαιτείται συναίνεση.\n\nΗ αίθουσα είναι σιωπηλή.", "en", "el", True),
])
def test_narrow_scope_and_paraphrases(before, after, source, target, missing):
    assert ai._missing_silence_consent([before], [after], source, target) is missing


def test_final_admission_other_backend():
    with pytest.raises(ai.EnhancementError, match="omitted the silence"):
        ai._translation_result(segments("Silence cannot be considered consent."),
                               segments("Η συναίνεση είναι απαραίτητη."), "en", "el")
