"""Bound the actual ecdd933 isolated retry's sentence coverage."""
from copy import deepcopy

import enhancements as ai
import pytest
from test_translation_duration_isolation import SOURCE, install, segments

# Actual QA 47499191691, artifact 15923858842 (first and retry outputs).
FIRST = [
    'Maria αποθήκευσε το απομαγνητοφωνημένο κείμενο ως αρχείο κείμενο; δεν αποθήκευσε την αρχική εγγραφή.',
    'Η απομαγνητοφώνηση ξεκίνησε σε 12 λεπτά. Η μετάφραση στα ελληνικά δεν έχει αρχίσει ακόμα.',
]
ACTUAL_RETRY = 'Η αποδοχή έγραψε 12 λεπτά.'
# Counterfactual corrected duration, with the same loss of the second sentence.
DURATION = 'Η απομαγνητοφώνηση διήρκεσε 12 λεπτά.'
PENDING = 'Η μετάφραση στα ελληνικά δεν έχει αρχίσει ακόμα.'


def test_correct_duration_alone_cannot_hide_omitted_sentence(monkeypatch):
    calls = install(monkeypatch, [FIRST, [DURATION]])
    with pytest.raises(ai.EnhancementError):
        ai.translate_segments(segments(SOURCE), 'el', 'en')
    assert len(calls) == 2


def test_exact_actual_initial_and_two_sentence_recovery(monkeypatch):
    calls = install(monkeypatch, [FIRST, [DURATION, PENDING]])
    original = segments(SOURCE)
    before = deepcopy(original)
    assert ai.translate_segments(original, 'el', 'en') == segments([FIRST[0], DURATION + ' ' + PENDING])
    assert original == before and len(calls) == 2
    assert calls[1]['messages'][1]['content'] == SOURCE[1]
    assert calls[1]['response_schema']['properties']['translations']['minItems'] == 2
    assert calls[1]['response_schema']['properties']['translations']['maxItems'] == 2


@pytest.mark.parametrize('bad', [[ACTUAL_RETRY], [DURATION, 'Translation into Greek has not started yet.'],
                                 [PENDING, DURATION], [FIRST[1], PENDING], [DURATION, ''],
                                 [DURATION.replace('12', '13'), PENDING],
                                 [DURATION.replace('λεπτά', 'ώρες'), PENDING],
                                 [FIRST[1].split('. ', 1)[0] + '.', PENDING]])
def test_actual_and_structurally_damaged_replies_rejected(monkeypatch, bad):
    calls = install(monkeypatch, [FIRST, bad])
    with pytest.raises(ai.EnhancementError):
        ai.translate_segments(segments(SOURCE), 'el', 'en')
    assert len(calls) == 2


def test_reverse_lone_entry_preserves_separator(monkeypatch):
    source = ['Η διαδικασία διήρκεσε 12 λεπτά.\t  Η πόρτα δεν άνοιξε.']
    calls = install(monkeypatch, [['The process started in 12 minutes. The door did not open.'],
                                  ['The process lasted 12 minutes.', 'The door did not open.']])
    assert ai.translate_segments(segments(source), 'en', 'el') == segments(['The process lasted 12 minutes.\t  The door did not open.'])
    assert len(calls) == 2 and calls[1]['messages'][1]['content'] == source[0]


@pytest.mark.parametrize('text', [
    'The process took 12 minutes.',
    'The process took 12 minutes. Dr. Jones arrived.',
    'The process took 12 minutes. See e.g. the recording.',
    'The process took 12 minutes. “Do not publish.”',
    "The process took 12 minutes. She said 'stop'.",
    'The process took 12 minutes. Did the room open?',
    'The process took 12 minutes.\nThe room is ready.',
    'The process took 12 minutes. ... The room is ready.',
    'The room is open. The room is ready.',
])
def test_ambiguous_boundaries_keep_existing_retry(text):
    assert ai._duration_sentence_parts(text, 'en') is None


def test_safe_decimal_and_byte_budget(monkeypatch):
    text = 'The process took 12.5 minutes.  The door is open.'
    assert ai._duration_sentence_parts(text, 'en') == (['The process took 12.5 minutes.', 'The door is open.'], ['  '])
    monkeypatch.setattr(ai, 'MAX_JSON_TRANSLATION_INPUT_BYTES', 70)
    assert ai._duration_sentence_parts(text, 'en') is None
