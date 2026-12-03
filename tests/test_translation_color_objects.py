"""Explicit object colors: actual corruption and bounded recovery."""
from copy import deepcopy

import pytest
import enhancements as ai
from test_translation_reference_recovery import install, segments

# Actual exact-head 7098998 artifact 15771077326, case holdout-en-el-objects-and-times.
SOURCE = [
    'Elena found a red folder, a blue cable, and a small microphone.',
    'She returned only the folder to Kostas; she kept the cable and microphone for the recording.',
    'The recording starts at 18:30, not at 18:03.',
]
ACTUAL = [
    'Elena βρήκε ένα κόκκινο φάκελο, ένα πράσινο καλώδιο και ένα μικρό μικροφώνιο.',
    'Επέστρεψε μόνο το φάκελο στο Κώστα; διατήρησε το καλώδιο και το μικροφώνιο για την εγγραφή.',
    'Η εγγραφή ξεκινά στις 18:30, όχι στις  18:03.',
]
GOOD = [ACTUAL[0].replace('πράσινο', 'μπλε'), *ACTUAL[1:]]


@pytest.fixture(autouse=True)
def clean_settings(monkeypatch):
    for key in ('LINKSCRIBE_TRANSLATION_MODEL', 'LINKSCRIBE_TRANSLATION_BACKEND',
                'LINKSCRIBE_OLLAMA_MODEL', 'LINKSCRIBE_OLLAMA_RETAIN_MODELS'):
        monkeypatch.delenv(key, raising=False)


def test_actual_color_error_uses_existing_retry(monkeypatch):
    calls = install(monkeypatch, [ACTUAL, GOOD])
    before = segments(SOURCE)
    original = deepcopy(before)
    assert ai.translate_segments(before, 'el', 'en') == segments(GOOD)
    assert before == original and len(calls) == 2
    assert calls[0]['response_schema'] == calls[1]['response_schema']
    assert calls[0]['messages'][1] == calls[1]['messages'][1]
    assert 'ακριβές χρώμα κάθε αντικειμένου' in calls[1]['messages'][0]['content']


@pytest.mark.parametrize('reply', [ACTUAL, [GOOD[0].replace('μπλε ', ''), *GOOD[1:]]])
def test_persistent_or_omitted_color_fails(monkeypatch, reply):
    calls = install(monkeypatch, [ACTUAL, reply])
    with pytest.raises(ai.EnhancementError, match='object color'):
        ai.translate_segments(segments(SOURCE), 'el', 'en')
    assert len(calls) == 2


def test_correct_first_attempt_not_retried(monkeypatch):
    calls = install(monkeypatch, [GOOD])
    assert ai.translate_segments(segments(SOURCE), 'el', 'en') == segments(GOOD)
    assert len(calls) == 1


def test_shared_recovery_budget(monkeypatch):
    monkeypatch.setattr(ai, 'MAX_TRANSLATION_BATCH_ITEMS', 1)
    calls = install(monkeypatch, [[ACTUAL[0]], [GOOD[0]], [ACTUAL[0]]])
    with pytest.raises(ai.EnhancementError, match='object color'):
        ai.translate_segments(segments([SOURCE[0], SOURCE[0]]), 'el', 'en')
    assert len(calls) == 3


def test_final_guard_for_other_backends():
    with pytest.raises(ai.EnhancementError, match='object color'):
        ai._translation_result(segments(SOURCE), segments(ACTUAL), 'en', 'el')


@pytest.mark.parametrize('source,target,before,after,conflict', [
    ('en', 'el', 'blue cable', 'πράσινο καλώδιο', True),
    ('el', 'en', 'τα ΚΌΚΚΙΝΑ κουτιά', 'green boxes', True),
    ('el', 'en', 'λευκή τσάντα', 'black bag', True),
    ('el', 'en', 'μαύρες καρέκλες', 'white chairs', True),
    ('en', 'el', 'red folder and blue cable', 'μπλε φάκελος και κόκκινο καλώδιο', True),
    ('en', 'el', 'red folder and blue cable', 'μπλε καλώδιο και κόκκινο φάκελο', False),
    ('en', 'el', 'white car', 'άσπρο αυτοκίνητο', False),
    ('en', 'el', 'red and blue cables', 'κόκκινα καλώδια', False),
    ('en', 'el', 'red cable or blue cable', 'κόκκινο καλώδιο', False),
    ('en', 'el', 'blue Monday', 'πράσινη Δευτέρα', False),
    ('en', 'el', 'blue cable', 'το καλώδιο είναι μπλε', False),
    ('en', 'el', 'red box', 'πράσινη τσάντα', False),
    ('en', 'el', 'blue cable', 'καλώδιο', False),
    (None, 'el', 'blue cable', 'πράσινο καλώδιο', False),
])
def test_narrow_scope(source, target, before, after, conflict):
    assert bool(ai._translation_color_conflicts([before], [after], source, target)) is conflict
