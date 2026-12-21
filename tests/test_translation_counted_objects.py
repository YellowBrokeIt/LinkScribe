"""Replay native artifact 17342463568 and synthetic scope controls."""
from copy import deepcopy

import enhancements as ai
import pytest
from test_translation_surplus_number_recovery import CASE, ACTUAL_COLOR_ONLY, split_reference
from test_translation_clipped_satoshi_unit import install, settings

# Actual native recovery at ed62cb5. The storage box is now correct, but
# the count has become a speech act; numerical validation alone accepts it.
ACTUAL = [
    'Στην αρχή της συνεδρίασης του κοινού αρχείου, Μαρία έλεγε 17 ηχογραφημένες συνεντεύξεις.',
    'Μόνο 3 ομιλητές έχουν συμφωνήσει να δημοσιοποιηθούν; τα άλλα ηχογραφήματα ήταν ακόμα προσωπικά.',
    'Γράφει τον αριθμό 42 σε μια κίτρινη ετικέτα για να αναγνωρίσει το κουτί αποθήκευσης, όχι για να απαριθμήσει τις συνεντεύξεις.',
    'Ο ομαδικός συμφωνήθηκε ότι η σιωπή ενός άτομου δεν πρέπει να θεωρείται ως άδεια για δημοσίευση.',
]


def test_exact_native_count_substitution_is_rejected():
    source = CASE['segments'][0]['text'].split('\n\n')[0]
    reference = CASE['reference_translations'][0].split('\n\n')[0]
    for before, after in ((split_reference(source), ACTUAL), ([source], [' '.join(ACTUAL)])):
        with pytest.raises(ai.EnhancementError, match='counting objects into a speech act'):
            ai._translation_result([{'text': s} for s in before], [{'text': s} for s in after], 'en', 'el')
    valid = [{'text': s} for s in split_reference(reference)]
    assert ai._translation_result([{'text': s} for s in split_reference(source)], valid, 'en', 'el') == valid


def test_native_bad_recovery_keeps_source_and_unloads(monkeypatch):
    source = deepcopy(CASE['segments'])
    snapshot = deepcopy(source)
    calls, controls = install(monkeypatch, [[ACTUAL_COLOR_ONLY], ACTUAL])
    with pytest.raises(ai.EnhancementError, match='counting objects into a speech act'):
        ai.translate_segments(source, 'el', 'en')
    assert source == snapshot and len(calls) == 2 and controls
    assert calls[0]['messages'][0]['content'].count(ai._INITIAL_COUNTED_OBJECT_GUIDANCE) == 1
    assert calls[1]['messages'][0]['content'].count(ai._COUNTED_OBJECT_GUIDANCE) == 1


@pytest.mark.parametrize('before,after', [
    ('Maria counted 17 recorded interviews.', 'Η Μαρία ΕΛΕΓΕ 17 ηχογραφημένες συνεντεύξεις.'),
    ('He counted 12 books.', 'Είπε 12 βιβλία.'),
    ('The volunteers counted 9 boxes.', 'Οι εθελοντές είπαν 9 κουτιά.'),
    ('They counted 4 boxes. They said yes.', 'Έλεγαν 4 κουτιά. Είπαν ναι.'),
])
def test_positive_substitutions(before, after):
    with pytest.raises(ai.EnhancementError, match='counting objects into a speech act'):
        ai._check_translation_counted_objects([{'text': before}], [{'text': after}], 'en', 'el')


@pytest.mark.parametrize('before,after', [
    ('Maria counted 17 recorded interviews.', 'Η Μαρία μέτρησε 17 ηχογραφημένες συνεντεύξεις.'),
    ('He counted 12 books.', 'Καταμέτρησε 12 βιβλία.'),
    ('She counted 4 boxes.', 'Βρήκε συνολικά 4 κουτιά.'),
    ('She counted 4 boxes and said 4 words.', 'Μέτρησε 4 κουτιά και είπε 4 λέξεις.'),
    ('He said 12 books.', 'Είπε 12 βιβλία.'),
    ('She counted 4 as valid votes.', 'Είπε 4 έγκυρες ψήφους.'),
    ('She counted on 4 friends.', 'Είπε 4 φίλους.'),
    ('She counted 4 boxes and reported them.', 'Είπε 4 κουτιά.'),
    ('He wrote "Maria counted 17 interviews".', 'Έγραψε «Η Μαρία έλεγε 17 συνεντεύξεις».'),
    ('She counted 4 boxes.', 'Είπε 5 κουτιά.'),  # existing numeric guard handles changed values
    ('She counted 4 boxes.', 'Μίλησε. Είπε 4 κουτιά.'),  # no alignment guessed
    ('She counted 4 boxes. He said 4 words.', 'Μέτρησε 4 κουτιά. Είπε 4 λέξεις.'),
])
def test_correct_or_ambiguous_context_not_rejected(before, after):
    ai._check_translation_counted_objects([{'text': before}], [{'text': after}], 'en', 'el')


def test_other_language_directions_not_changed():
    ai._check_translation_counted_objects([{'text': 'She counted 4 boxes.'}],
                                          [{'text': 'Είπε 4 κουτιά.'}], 'en', 'en')


@pytest.mark.parametrize('before,expected', [
    ('Maria counted 17 recorded interviews. Only 3 speakers had agreed.', True),
    ('They counted 4 boxes. They said yes.', True),
    ('They counted 4 boxes and said 4 words.', False),
    ('He said 12 books.', False),
    ('She counted 4 as valid votes.', False),
    ('He wrote "Maria counted 17 interviews".', False),
    ('She counted on 4 friends.', False),
])
def test_first_request_count_guidance_is_sentence_local(before, expected):
    hint = ai._initial_counted_object_guidance([before], 'en', 'el')
    assert (ai._INITIAL_COUNTED_OBJECT_GUIDANCE in hint) is expected
    assert ai._initial_counted_object_guidance([before], 'el', 'en') == ''


def test_native_count_failure_ordinary_request_gets_guidance(monkeypatch):
    # Actual first response from 980a085 artifact 17424824253 (first sentence).
    original = [{'text': 'At the start of the community archive meeting, Maria counted 17 recorded interviews.',
                 'start': 0.5, 'end': 10.5, 'speaker': 'Speaker 1'}]
    snapshot = deepcopy(original)
    observed = 'Στην αρχή της συνάντησης του κοινωνικού αρχείου, Μαρία έλεγε 17 ηχογραφήσεις.'
    calls, controls = install(monkeypatch, [[observed]])
    with pytest.raises(ai.EnhancementError, match='counting objects into a speech act'):
        ai.translate_segments(original, 'el', 'en')
    assert original == snapshot and len(calls) == 1 and controls
    assert calls[0]['messages'][0]['content'].count(ai._INITIAL_COUNTED_OBJECT_GUIDANCE) == 1
    assert 'έλεγε' not in ai._INITIAL_COUNTED_OBJECT_GUIDANCE
    correct = 'Στην αρχή της συνάντησης του κοινοτικού αρχείου, η Μαρία μέτρησε 17 ηχογραφημένες συνεντεύξεις.'
    calls, controls = install(monkeypatch, [[correct]])
    assert ai.translate_segments(original, 'el', 'en') == [{**original[0], 'text': correct}]
    assert original == snapshot and len(calls) == 1 and controls
