"""A duration recovery must not silently erase the adjacent negated action."""
from copy import deepcopy

import pytest
import enhancements as ai
from test_translation_reference_recovery import install, segments

# Actual source and two responses from exact-head artifact 15767490151.
SOURCE = [
    'Maria saved the transcript as a text file; she did not save the original recording.',
    'Transcription took 12 minutes. Translation into Greek has not started yet.',
]
FIRST = [
    'Maria αποστέλλει το απομαγνητοφωνημένο κείμενο ως αρχείο κείμενου; δεν αποθήκευσε το αρχικό αυτοκινητάκι.',
    'Η απομαγνητοφώνηση ξεκίνησε σε 12 λεπτά. Η μετάφραση στα ελληνικά δεν έχει ξεκινήσει ακόμα.',
]
ACTUAL = [
    'Maria αποθήκευσε το απομαγνητοφωνημένο κείμε. Αποθήκευσε το αρχικό απομαγνητοφωνημένο κείμενο;',
    'Η απομαγνητοφώνηση διήρκεσε 12 λεπτά. Η μετάφραση στα ελληνικά δεν έχει ξεκινήσει ακόμα.',
]
GOOD = [
    'Η Μαρία αποθήκευσε το απομαγνητοφωνημένο κείμενο ως αρχείο κειμένου, αλλά δεν αποθήκευσε την αρχική ηχογράφηση.',
    ACTUAL[1],
]

@pytest.fixture(autouse=True)
def clean_settings(monkeypatch):
    for key in ('LINKSCRIBE_TRANSLATION_MODEL', 'LINKSCRIBE_TRANSLATION_BACKEND',
                'LINKSCRIBE_OLLAMA_MODEL', 'LINKSCRIBE_OLLAMA_RETAIN_MODELS'):
        monkeypatch.delenv(key, raising=False)


def test_actual_duration_retry_regression_rejected(monkeypatch):
    calls = install(monkeypatch, [FIRST, ACTUAL])
    before = segments(SOURCE)
    original = deepcopy(before)
    with pytest.raises(ai.EnhancementError, match='explicit contrast'):
        ai.translate_segments(before, 'el', 'en')
    assert len(calls) == 2 and before == original
    assert calls[0]['response_schema'] == calls[1]['response_schema']
    assert calls[0]['messages'][1] == calls[1]['messages'][1]
    assert 'Μην μετατρέπεις μια αρνητική δήλωση' in calls[1]['messages'][0]['content']


def test_corrected_duration_retry_accepted(monkeypatch):
    calls = install(monkeypatch, [FIRST, GOOD])
    assert ai.translate_segments(segments(SOURCE), 'el', 'en') == segments(GOOD)
    assert len(calls) == 2


def test_direct_contrast_loss_uses_existing_retry(monkeypatch):
    calls = install(monkeypatch, [[ACTUAL[0]], [GOOD[0]]])
    assert ai.translate_segments(segments(SOURCE[:1]), 'el', 'en') == segments(GOOD[:1])
    assert len(calls) == 2


def test_correct_initial_does_not_retry(monkeypatch):
    calls = install(monkeypatch, [GOOD])
    assert ai.translate_segments(segments(SOURCE), 'el', 'en') == segments(GOOD)
    assert len(calls) == 1
    assert 'Μην μετατρέπεις μια αρνητική δήλωση' not in calls[0]['messages'][0]['content']


def test_no_second_retry(monkeypatch):
    monkeypatch.setattr(ai, 'MAX_TRANSLATION_BATCH_ITEMS', 1)
    calls = install(monkeypatch, [[ACTUAL[0]], [GOOD[0]], [ACTUAL[0]]])
    with pytest.raises(ai.EnhancementError, match='explicit contrast'):
        ai.translate_segments(segments([SOURCE[0], SOURCE[0]]), 'el', 'en')
    assert len(calls) == 3


def test_other_backend_final_guard():
    with pytest.raises(ai.EnhancementError, match='explicit contrast'):
        ai._translation_result(segments(SOURCE), segments(ACTUAL), 'en', 'el')


@pytest.mark.parametrize('before,after,expected', [
    (SOURCE[0], ACTUAL[0], True),
    ('She checked the cable; she didn’t check the microphone.', 'Έλεγξε το καλώδιο και το μικρόφωνο.', True),
    ('They opened the red box; they did not open the blue one.', 'Άνοιξαν το κόκκινο και το μπλε κουτί.', True),
    (SOURCE[0], GOOD[0], False),
    (SOURCE[0], 'Η Μαρία αποθήκευσε μόνο το κείμενο.', False),
    (SOURCE[0], 'Αποθήκευσε το κείμενο χωρίς την αρχική ηχογράφηση.', False),
    (SOURCE[0], 'Αποθήκευσε το κείμενο· η αρχική ηχογράφηση έμεινε εκτός αποθήκευσης.', False),
    (SOURCE[0], 'Η Μαρία αποθήκευσε το κείμενο, δέv αποθήκευσε την ηχογράφηση.', True),
    ('She checked the cable; she did not open the door.', 'Έλεγξε το καλώδιο και άνοιξε την πόρτα.', False),
    ('She never opened the door; she did not open the window.', 'Άνοιξε την πόρτα και το παράθυρο.', False),
    ('She wrote a letter; she did not write a report.', 'Έγραψε επιστολή και έκθεση.', False),
    ('She opened the box. She did not open the door.', 'Άνοιξε το κουτί και την πόρτα.', False),
])
def test_narrow_scope_and_paraphrases(before, after, expected):
    assert ai._missing_translation_action_contrast([before], [after], 'en', 'el') is expected
    assert not ai._missing_translation_action_contrast([before], [after], None, 'el')
    assert not ai._missing_translation_action_contrast([before], [after], 'el', 'en')
