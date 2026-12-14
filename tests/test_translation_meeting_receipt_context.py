"""Request-local distinctions from actual 0d215e3 language artifact 16748096315.
Reference replies are synthetic; this tests request construction, not inference.
"""
from copy import deepcopy
import pytest
import enhancements as ai
from test_translation_near_copy import install, segments

MEETING_HINT = 'Meeting/interview distinction:'
RECEIPT_HINT = 'Financial receipt means'
MEETING_CASES = [
    'At the start of the community archive meeting, Maria counted 17 recorded interviews.',
    'Before closing the meeting, Maria read the schedule again. Two volunteers would compare each long interview.',
    'The last review session would begin at 16:30. The meeting ended without approval to publish any additional interviews.',
]
RECEIPT_CASES = [
    'The receipt shows €12.50 for 2 items.',
    'The next discussion concerned a receipt showing €12.50 for replacement batteries.',
    'Keep the receipt for the purchase.',
]

@pytest.mark.parametrize('text', MEETING_CASES)
def test_meeting_context_distinguishes_two_events(text):
    hint = ai._translation_context_guidance(segments(text), 'en', 'el')
    assert MEETING_HINT in hint and 'συνάντηση' in hint and 'συνέντευξη' in hint

@pytest.mark.parametrize('text', RECEIPT_CASES)
def test_receipt_context_identifies_payment_document(text):
    hint = ai._translation_context_guidance(segments(text), 'en', 'el')
    assert RECEIPT_HINT in hint and 'απόδειξη' in hint

@pytest.mark.parametrize('text', ['The receipt of the file was confirmed.', 'The receipt of the email was confirmed.',
    'Meeting the speaker was a pleasure. The interview went well.', 'They recorded an interview.',
    'The meeting ended.', 'The receipt was on the table.'])
def test_ambiguous_or_unrelated_context_has_no_new_hints(text):
    hint = ai._translation_context_guidance(segments(text), 'en', 'el')
    assert MEETING_HINT not in hint and RECEIPT_HINT not in hint

@pytest.mark.parametrize('source,target', [('en','en'), ('el','en'), (None,'el')])
def test_hints_are_direction_specific(source,target):
    hint = ai._translation_context_guidance(segments(MEETING_CASES[0], RECEIPT_CASES[0]), source,target)
    assert MEETING_HINT not in hint and RECEIPT_HINT not in hint


def test_request_local_hints_preserve_inputs_and_no_extra_calls(monkeypatch):
    monkeypatch.setattr(ai, 'MAX_TRANSLATION_BATCH_ITEMS', 1)
    original = segments(MEETING_CASES[0], RECEIPT_CASES[0], 'The volunteers left.')
    before = deepcopy(original)
    replies = ['Στην αρχή της συνάντησης του κοινοτικού αρχείου, η Μαρία μέτρησε 17 ηχογραφημένες συνεντεύξεις.',
               'Η απόδειξη αναγράφει €12,50 για 2 είδη.', 'Οι εθελοντές έφυγαν.']
    calls = install(monkeypatch, [[r] for r in replies])
    assert ai.translate_segments(original, 'el', 'en') == segments(*replies)
    assert original == before and len(calls) == 3
    system = [c['messages'][0]['content'] for c in calls]
    assert [MEETING_HINT in s for s in system] == [True, False, False]
    assert [RECEIPT_HINT in s for s in system] == [False, True, False]
    for c in calls:
        assert c['response_schema']['properties']['translations']['maxItems'] == 1
