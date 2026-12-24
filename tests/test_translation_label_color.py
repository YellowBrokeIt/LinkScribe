"""Color label substitution observed in native artifact 16874277698."""
from copy import deepcopy

import enhancements as ai
import pytest
from test_translation_reference_recovery import install, segments

SOURCE = "At the start of the community archive meeting, Maria counted 17 recorded interviews. Only 3 speakers had agreed to public release; the other recordings were still private. She wrote the number 42 on a yellow label to identify the storage box, not to count the interviews. The group agreed that a person's silence must never be treated as permission to publish."
ACTUAL = 'Στην αρχή της συνάντησης του κοινωνικού αρχείου, Μαρία έλεγε 17 ηχογραφήσεις. Μόνο 3 ομιλητές έχουν συμφωνήσει να δημοσιοποιηθούν; τα άλλα καταγραφήματα ήταν ακόμα προσωπικά. Εγράφει τον αριθμό 42 σε ένα κόκκινο ετικέτα για να ταυτοποιηθεί η συστοιχία, όχι για να αριθμήσει τις ηχογραφήσε: Η ομάδα συμφωνήθηκε ότι η σιωπή ενός άτομου δεν πρέπει να αντισταθεί ως άδεια για δημοσίευση.'
REFERENCE = 'Στην αρχή της συνάντησης για το κοινοτικό αρχείο, η Μαρία μέτρησε 17 ηχογραφημένες συνεντεύξεις. Μόνο 3 ομιλητές είχαν συμφωνήσει στη δημόσια δημοσίευση· οι υπόλοιπες ηχογραφήσεις παρέμεναν ιδιωτικές. Έγραψε τον αριθμό 42 σε μια κίτρινη ετικέτα για να αναγνωρίζεται το κουτί αποθήκευσης, όχι για να μετρήσει τις συνεντεύξεις. Η ομάδα συμφώνησε ότι η σιωπή ενός προσώπου δεν πρέπει ποτέ να θεωρείται άδεια δημοσίευσης.'


def test_actual_label_conflict():
    assert ai._translation_color_conflicts([SOURCE], [ACTUAL], 'en', 'el') == [(0, 'label', 'yellow')]
    with pytest.raises(ai.EnhancementError, match='object color'):
        ai._translation_result(segments([SOURCE]), segments([ACTUAL]), 'en', 'el')


def test_actual_label_retry(monkeypatch):
    calls = install(monkeypatch, [[ACTUAL], [REFERENCE]])
    source = segments([SOURCE])
    before = deepcopy(source)
    assert ai.translate_segments(source, 'el', 'en') == segments([REFERENCE])
    assert source == before and len(calls) == 2
    assert 'yellow label = κίτρινη ετικέτα' in calls[1]['messages'][0]['content']


@pytest.mark.parametrize('bad', [ACTUAL, REFERENCE.replace('κίτρινη ', '')])
def test_label_retry_fails_closed(monkeypatch, bad):
    calls = install(monkeypatch, [[ACTUAL], [bad]])
    source = segments([SOURCE])
    before = deepcopy(source)
    with pytest.raises(ai.EnhancementError, match='object color'):
        ai.translate_segments(source, 'el', 'en')
    assert source == before and len(calls) == 2


@pytest.mark.parametrize('before,after,source,target,expected', [
    ('yellow labels', 'κόκκινες ετικέτες', 'en', 'el', True),
    ('της ΚΊΤΡΙΝΗΣ ετικέτας', 'the blue label', 'el', 'en', True),
    ('κίτρινων ετικετών', 'yellow labels', 'el', 'en', False),
    ('yellow label', 'κίτρινη ετικέτα', 'en', 'el', False),
    ('red and blue labels', 'μπλε ετικέτες', 'en', 'el', False),
    ('yellow label', 'κόκκινο κουτί', 'en', 'el', False),
    ('red labels and blue labels', 'μπλε ετικέτες', 'en', 'el', False),
    ('yellow labeled box', 'κόκκινη ετικέτα', 'en', 'el', False),
])
def test_label_color_scope(before, after, source, target, expected):
    assert bool(ai._translation_color_conflicts([before], [after], source, target)) is expected
