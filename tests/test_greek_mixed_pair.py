import pytest
import enhancements as e

SOURCE = '[speaker="Speaker 1"] Έλεγχος 24 εικόνων.\n\nΑναμένονται 12 απαντήσεις.'
GOOD = ['[speaker="Speaker 1"] Έλεγχος 24 εικόνων.', 'Εκκρεμούν 12 απαντήσεις.']


def test_exact_label_projection_and_separate_parts():
    result = e._project_greek_mixed_pair(SOURCE, GOOD)
    assert result['_mixed_parts'] == ['[Speaker 1] Έλεγχος 24 εικόνων.', 'Εκκρεμούν 12 απαντήσεις.']
    assert result['notes'] == ' '.join(result['_mixed_parts'])
    assert len('\n\n'.join(result['_mixed_parts']).encode()) < len(SOURCE.encode())


@pytest.mark.parametrize('bad', [
    GOOD[:1],
    ['Έλεγχος 24 εικόνων.', GOOD[1]],
    ['[speaker="Speaker 2"] Έλεγχος 24 εικόνων.', GOOD[1]],
    [GOOD[0], '[speaker="Speaker 1"] Εκκρεμούν 12 απαντήσεις.'],
    ['[speaker="Speaker 1"] Έλεγχος 12 εικόνων.', 'Εκκρεμούν 24 απαντήσεις.'],
    ['[speaker="Speaker 1"] Έλεγχος εικόνων.', GOOD[1]],
    [GOOD[0], 'Εκκρεμούν 12 και 6 απαντήσεις.'],
    [GOOD[0], 'Εκκρεμούν 12 απαντήσεις. [Speaker 1]'],
])
def test_reject_label_number_and_count_changes(bad):
    with pytest.raises(e.EnhancementError):
        e._project_greek_mixed_pair(SOURCE, bad)


def test_reject_bracket_collision_in_source():
    with pytest.raises(e.EnhancementError):
        e._project_greek_mixed_pair(SOURCE.replace('εικόνων', 'εικόνων [Speaker 2]'), GOOD)


def test_trial_is_default_off():
    assert e._SUMMARY_MIXED_PAIR_TRIAL.get() is False
