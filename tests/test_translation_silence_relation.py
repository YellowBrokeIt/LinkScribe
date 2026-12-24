"""Retained actual response from artifact 17232523029; corrected reply is synthetic."""
from copy import deepcopy
import pytest
import enhancements as ai
from test_translation_near_copy import install, segments, GREEK

SOURCE = "At the start of the community archive meeting, Maria counted 17 recorded interviews. Only 3 speakers had agreed to public release; the other recordings were still private. She wrote the number 42 on a yellow label to identify the storage box, not to count the interviews. The group agreed that a person's silence must never be treated as permission to publish."
ACTUAL = 'Στην αρχή της συνάντησης του κοινωνικού αρχείου, Μαρία έλεξε 17 ηχογραφήσεις. Μόνο 3 ομιλητές έχαθε συμφωνία να δημοσιοποιηθούν; τα άλλα καταγραφήματα ήταν ακόμα προσωπικά. Εγράφει τον αριθμό 42 σε ένα κίτρινο ετικέτα για να αναγνωρίσει το συρματοφορτού, όχι για να αριθμήσει τις ηχογραφήσε: Η ομάδα συμφωνήθηκε ότι η σιωπή ενός άτομου δεν πρέπει να αντισταθεί ως άδεια να δημοσιοποιηθεί.'
GOOD = GREEK.split("\n\n")[0]


def test_actual_response_not_admitted():
    with pytest.raises(ai.EnhancementError, match="omitted the silence"):
        ai._translation_result(segments(SOURCE), segments(ACTUAL), "en", "el")


def test_actual_response_uses_existing_retry(monkeypatch):
    source = segments(SOURCE)
    before = deepcopy(source)
    calls = install(monkeypatch, [[ACTUAL], [GOOD]])
    assert ai.translate_segments(source, "el", "en") == segments(GOOD)
    assert source == before and len(calls) == 2
    assert all("θεωρείται" in call["messages"][0]["content"] for call in calls)


def test_repeated_conflict_rejected(monkeypatch):
    calls = install(monkeypatch, [[ACTUAL], [ACTUAL]])
    with pytest.raises(ai.EnhancementError, match="omitted the silence"):
        ai.translate_segments(segments(SOURCE), "el", "en")
    assert len(calls) == 2


@pytest.mark.parametrize("before,after,expected", [
    ("Silence must never be treated as permission.", "Η σιωπή δεν πρέπει να αντισταθεί ως άδεια.", True),
    ("Silence cannot be considered consent.", "Η σιωπή δεν μπορεί να θεωρηθεί συναίνεση.", False),
    ("Silence must never be treated as permission.", "Η απουσία απάντησης δεν συνιστά άδεια.", False),
    ("Silence must never be treated as permission. People resisted.", "Η σιωπή δεν πρέπει να αντισταθεί ως άδεια.", False),
    ("Silence must never be treated as permission.", "Η σιωπή δεν θεωρείται άδεια. Οι άνθρωποι αντιστάθηκαν.", False),
    ("Silence was treated as permission.", "Η σιωπή δεν πρέπει να αντισταθεί ως άδεια.", False),
    ("Silence must never be treated as permission.", "Η σιωπή δεν πρέπει να αντισταθεί. Η άδεια εκδόθηκε.", False),
    ("Silence must never be treated as permission.\n\nPeople protested.", "Η σιωπή δεν πρέπει να αντισταθεί ως άδεια.\n\nΟι άνθρωποι διαμαρτυρήθηκαν.", True),
])
def test_relation_scope(before, after, expected):
    assert ai._missing_silence_consent([before], [after], "en", "el") is expected
