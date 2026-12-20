"""Native recovery artifact 17340896193, plus synthetic scope controls."""
from copy import deepcopy

import enhancements as ai
import pytest
from test_translation_surplus_number_recovery import CASE, ACTUAL_COLOR_ONLY
from test_translation_clipped_satoshi_unit import install

# Actual native recovery, unchanged (one request at 8a6b87f).
ACTUAL = [
    'Στην αρχή της συνάντησης του κοινού αρχείου, Μαρία έλεγε 17 ηχογραφημένες συνεντεύξεις.',
    'Μόνο 3 ομιλητές έχουν συμφωνήσει να δημοσιοποιηθούν; τα άλλα ηχογραφήματα ήταν ακόμα προσωπικά.',
    'Γράφει τον αριθμό 42 σε μια κίτρινη ετικέτα για να ταυτοποιηθεί η συστοιχία, όχι για να αριθμήσει τις συνεντεύξεις.',
    'Η ομάδα συμφώνησε ότι η σιωπή ενός άτομου δεν πρέπει να θεωρείται ως άδεια για δημοσίευση.',
]


def test_native_structural_success_with_wrong_container_is_rejected(monkeypatch):
    source = deepcopy(CASE['segments'])
    snapshot = deepcopy(source)
    calls, controls = install(monkeypatch, [[ACTUAL_COLOR_ONLY], ACTUAL])
    with pytest.raises(ai.EnhancementError, match='storage box into an array'):
        ai.translate_segments(source, 'el', 'en')
    assert source == snapshot and len(calls) == 2 and controls
    assert 'κουτί αποθήκευσης' not in calls[0]['messages'][0]['content']
    assert 'κουτί αποθήκευσης' in calls[1]['messages'][0]['content']


@pytest.mark.parametrize('before,after', [
    ('The storage box is here.', 'Η συστοιχία είναι εδώ.'),
    ('She labeled the storage boxes.', 'Σήμανε τις συστοιχίες.'),
    ('The label is on the storage box.', 'Η ετικέτα είναι πάνω στη ΣΥΣΤΟΙΧΊΑ.'),
])
def test_positive_conflict(before, after):
    with pytest.raises(ai.EnhancementError, match='storage box into an array'):
        ai._check_translation_storage_box([{'text': before}], [{'text': after}], 'en', 'el')


@pytest.mark.parametrize('before,after', [
    ('The storage box is here.', 'Το κουτί αποθήκευσης είναι εδώ.'),
    ('She labeled the storage boxes.', 'Σήμανε τα κιβώτια.'),
    ('The storage box is here.', 'Το δοχείο είναι εδώ.'),
    ('The storage box is here.', 'Η συσκευασία είναι εδώ.'),
    ('The storage box contains a battery bank.', 'Το κουτί περιέχει μια συστοιχία.'),
    ('The storage box contains a battery bank.', 'Η συστοιχία είναι εδώ.'),
    ('The array is here.', 'Η συστοιχία είναι εδώ.'),
    ('The storage drive is here.', 'Η συστοιχία είναι εδώ.'),
    ('The storage box is beside the array.', 'Η θήκη βρίσκεται δίπλα στη συστοιχία.'),
])
def test_valid_or_ambiguous_context_not_rejected(before, after):
    ai._check_translation_storage_box([{'text': before}], [{'text': after}], 'en', 'el')


def test_other_language_directions_unchanged():
    ai._check_translation_storage_box([{'text': 'Storage box'}], [{'text': 'συστοιχία'}], 'en', 'en')


def test_exact_native_result_guard_and_valid_reference():
    from test_translation_surplus_number_recovery import split_reference
    paragraph = CASE['segments'][0]['text'].split('\n\n')[0]
    source = [{'text': text} for text in split_reference(paragraph)]
    actual = [{'text': text} for text in ACTUAL]
    with pytest.raises(ai.EnhancementError, match='storage box into an array'):
        ai._translation_result(source, actual, 'en', 'el')
    valid = [{'text': text} for text in split_reference(CASE['reference_translations'][0].split('\n\n')[0])]
    assert ai._translation_result(source, valid, 'en', 'el') == valid
