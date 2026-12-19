"""Regression for the full-batch copy in bfced58, not new model inference."""
from copy import deepcopy

import pytest
import enhancements as ai

# Actual QA 47493688212, translation artifact 15922670883.
SOURCE = [
    'Maria saved the transcript as a text file; she did not save the original recording.',
    'Transcription took 12 minutes. Translation into Greek has not started yet.',
]
INITIAL = [
    'Maria αποθήκευσε το απομαγνητοφωνημένο κείμενο ως αρχείο κείμενο; δεν αποθήκευσε την αρχική εγγραφή.',
    'Η απομαγνητοφώνηση ξεκίνησε σε 12 λεπτά. Η μετάφραση στα ελληνικά δεν έχει αρχίσει ακόμα.',
]
CORRECTED = 'Η απομαγνητοφώνηση διήρκεσε 12 λεπτά. Η μετάφραση στα ελληνικά δεν έχει αρχίσει ακόμα.'


def segments(texts):
    return [{'start': i * 5.5, 'end': (i + 1) * 5.5, 'speaker': 'Speaker 1', 'text': text}
            for i, text in enumerate(texts)]


def install(monkeypatch, replies):
    calls = []
    replies = iter(replies)
    def respond(payload):
        calls.append(deepcopy(payload))
        return {'translations': next(replies)}
    monkeypatch.setattr(ai, '_ollama', respond)
    return calls


def test_actual_full_batch_copy_is_replaced_by_isolated_raw_duration_retry(monkeypatch):
    first, second = CORRECTED.split('. ', 1)
    calls = install(monkeypatch, [INITIAL, [first + '.', second]])
    original = segments(SOURCE)
    before = deepcopy(original)
    assert ai.translate_segments(original, 'el', 'en') == segments([INITIAL[0], CORRECTED])
    assert original == before and len(calls) == 2
    assert calls[1]['messages'][1]['content'] == SOURCE[1]
    assert 'Original-recording distinction' not in calls[1]['messages'][0]['content']
    assert calls[1]['response_schema']['properties']['translations']['minItems'] == 2
    assert calls[1]['response_schema']['properties']['translations']['maxItems'] == 2


@pytest.mark.parametrize('bad', [[*SOURCE], [SOURCE[1]], [INITIAL[1]],
    [CORRECTED.replace('12', '13')], ['Η απομαγνητοφώνηση: 12 λεπτά.'],
    [CORRECTED.replace('λεπτά', 'ώρες')]])
def test_bad_recovery_rejected_without_another_request(monkeypatch, bad):
    calls = install(monkeypatch, [INITIAL, bad])
    with pytest.raises(ai.EnhancementError):
        ai.translate_segments(segments(SOURCE), 'el', 'en')
    assert len(calls) == 2


def test_multi_entry_duration_recovery_remaps_nonzero_indices(monkeypatch):
    source = ['The room is ready.', 'The process took 12 minutes.', 'The door is open.', 'The meeting lasted 2 hours.']
    initial = ['Η αίθουσα είναι έτοιμη.', 'Η διαδικασία ξεκίνησε σε 12 λεπτά.', 'Η πόρτα είναι ανοιχτή.', 'Η συνάντηση ξεκίνησε σε 2 ώρες.']
    fixed = ['Η διαδικασία διήρκεσε 12 λεπτά.', 'Η συνάντηση διήρκεσε 2 ώρες.']
    calls = install(monkeypatch, [initial, fixed])
    assert ai.translate_segments(segments(source), 'el', 'en') == segments([initial[0], fixed[0], initial[2], fixed[1]])
    assert len(calls) == 2
    assert source[0] not in calls[1]['messages'][1]['content']
    assert source[2] not in calls[1]['messages'][1]['content']
    assert calls[1]['response_schema']['properties']['translations']['maxItems'] == 2


def test_reverse_duration_isolation(monkeypatch):
    source = ['Η πόρτα είναι ανοιχτή.', 'Η διαδικασία διήρκεσε 12 λεπτά.']
    initial = ['The door is open.', 'The process started in 12 minutes.']
    calls = install(monkeypatch, [initial, ['The process lasted 12 minutes.']])
    assert ai.translate_segments(segments(source), 'en', 'el') == segments([initial[0], 'The process lasted 12 minutes.'])
    assert calls[1]['messages'][1]['content'] == source[1]


def test_neighbor_numeric_damage_prevents_isolation(monkeypatch):
    source = ['The room has 3 chairs.', SOURCE[1]]
    initial = ['Η αίθουσα έχει 4 καρέκλες.', INITIAL[1]]
    fixed = ['Η αίθουσα έχει 3 καρέκλες.', CORRECTED]
    calls = install(monkeypatch, [initial, fixed])
    assert ai.translate_segments(segments(source), 'el', 'en') == segments(fixed)
    assert source[0] in calls[1]['messages'][1]['content']
    assert calls[1]['response_schema']['properties']['translations']['maxItems'] == 2


def test_fragments_and_incomplete_storage_contrast_do_not_isolate():
    required = ai._duration_recovery_pairs(SOURCE, INITIAL, [True, True], 'en', 'el')
    assert ai._isolatable_duration_entries(SOURCE, INITIAL, [True, True], required, 'en', 'el') == [1]
    assert not ai._isolatable_duration_entries(SOURCE, INITIAL, [False, True], required, 'en', 'el')
    broken_neighbor = INITIAL[0].replace('αποθήκευσε', 'αποστήλησε', 1)
    assert not ai._isolatable_duration_entries(SOURCE, [broken_neighbor, INITIAL[1]], [True, True], required, 'en', 'el')
