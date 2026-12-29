"""Actual 0dd9103 native unit-loss reply; synthetic recovery controls, not new inference."""
from copy import deepcopy
import json

import enhancements as ai
import pytest

SOURCE = [
    'The receipt shows €12.50 for 2 items. The separate transfer is 5,000 sats, not 500 sats.',
    'The note mentions Bitcoin. It does not say that euros and sats are the same unit.',
]
# Actual artifact 16752116970, development Bitcoin case, first inference response.
ACTUAL = [
    'Η απόδειξη δείχνει €12,50 για 2 προϊόντα. Η αποχώρηση είναι 5.000 sats, όχι 500 s. ',
    'Η σημείωση αναφέρει Βιτκόιν. Δεν λέει ότι οι ευρώ και οι sats είναι ίδια μονάδα.',
]
REFERENCE = 'Η απόδειξη δείχνει €12,50 για 2 είδη. Η ξεχωριστή μεταφορά είναι 5000 sats, όχι 500 sats.'


def segments(texts):
    return [{'text': text, 'start': 1.0 + 6 * i, 'end': 7.0 + 6 * i, 'speaker': 'Speaker 1'}
            for i, text in enumerate(texts)]


@pytest.fixture(autouse=True)
def settings(monkeypatch):
    monkeypatch.setenv('LINKSCRIBE_TRANSLATION_BACKEND', 'ollama')
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', 'qwen3:4b')
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_THREADS', '4')
    monkeypatch.delenv('LINKSCRIBE_TRANSLATION_MODEL', raising=False)
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_RETAIN_MODELS', raising=False)


def install(monkeypatch, replies):
    calls, controls = [], []
    replies = iter(replies)

    def reply(path, payload, timeout):
        assert path == '/api/chat'
        if ai.is_ollama_control_request(payload):
            controls.append(deepcopy(payload))
            assert timeout == 5
            return {'done': True, 'done_reason': 'unload'}
        assert timeout == 240
        calls.append(deepcopy(payload))
        return {'done': True, 'done_reason': 'stop', 'message': {
            'role': 'assistant', 'content': json.dumps({'translations': next(replies)})}}

    monkeypatch.setattr(ai, 'local_ollama_json', reply)
    return calls, controls


def test_actual_unit_loss_gets_one_whole_entry_recovery(monkeypatch):
    source = segments(SOURCE)
    snapshot = deepcopy(source)
    calls, controls = install(monkeypatch, [ACTUAL, [REFERENCE]])
    assert ai.translate_segments(source, 'el', 'en') == segments([REFERENCE, ACTUAL[1].replace('Βιτκόιν', 'Bitcoin')])
    assert source == snapshot and len(calls) == 2 and controls
    assert calls[1]['messages'][1] == {'role': 'user', 'content': SOURCE[0]}
    assert 'sats in full after EACH corresponding amount' in calls[1]['messages'][0]['content']
    assert 'Financial receipt means' in calls[1]['messages'][0]['content']
    assert calls[1]['format']['properties']['translations']['maxItems'] == 1
    assert calls[0]['format']['properties']['translations']['maxItems'] == 2
    for key in ('model', 'options', 'think', 'stream'):
        assert calls[1][key] == calls[0][key]


def test_correct_financial_units_need_no_retry(monkeypatch):
    valid = REFERENCE.replace('5000 sats', '5.000 σατόσι')
    calls, _ = install(monkeypatch, [[valid, ACTUAL[1]]])
    assert ai.translate_segments(segments(SOURCE), 'el', 'en') == segments([valid, ACTUAL[1].replace('Βιτκόιν', 'Bitcoin')])
    assert len(calls) == 1


@pytest.mark.parametrize('bad', [
    [ACTUAL[0]], [REFERENCE.replace('500 sats', '500 ευρώ')],
    [REFERENCE.replace('500 sats', '50 sats')], [SOURCE[0]], [],
    [REFERENCE, ACTUAL[1]], [' '], [None],
])
def test_failed_recovery_is_not_saved_or_retried(monkeypatch, bad):
    original = segments(SOURCE)
    before = deepcopy(original)
    calls, _ = install(monkeypatch, [ACTUAL, bad])
    with pytest.raises(ai.EnhancementError, match='financial amount or its unit; recovery failed'):
        ai.translate_segments(original, 'el', 'en')
    assert original == before and len(calls) == 2


@pytest.mark.parametrize('bad', [
    ACTUAL[0].replace('500 s.', '500 seconds.'),
    ACTUAL[0].replace('500 s.', '500.'),
    ACTUAL[0].replace('500 s.', '500 ευρώ.'),
    ACTUAL[0].replace('500 s.', '50 s.'),
    ACTUAL[0].replace('5.000 sats', '5.000 s'),
    ACTUAL[0].replace('€12,50', '12,50'),
])
def test_unrelated_or_multiple_financial_defects_still_fail_without_retry(monkeypatch, bad):
    original = segments(SOURCE)
    before = deepcopy(original)
    calls, _ = install(monkeypatch, [[bad, ACTUAL[1]]])
    with pytest.raises(ai.EnhancementError):
        ai.translate_segments(original, 'el', 'en')
    assert original == before and len(calls) == 1


def test_bad_neighbor_blocks_isolation(monkeypatch):
    original = segments([SOURCE[0], 'There are 3 books.'])
    before = deepcopy(original)
    calls, _ = install(monkeypatch, [[ACTUAL[0], 'Υπάρχουν 4 βιβλία.']])
    with pytest.raises(ai.EnhancementError):
        ai.translate_segments(original, 'el', 'en')
    assert original == before and len(calls) == 1


def test_recovery_budget_shared_across_batches(monkeypatch):
    monkeypatch.setattr(ai, 'MAX_TRANSLATION_BATCH_ITEMS', 1)
    original = segments([SOURCE[0], SOURCE[0]])
    before = deepcopy(original)
    calls, _ = install(monkeypatch, [[ACTUAL[0]], [REFERENCE], [ACTUAL[0]]])
    with pytest.raises(ai.EnhancementError, match='financial amount or its unit'):
        ai.translate_segments(original, 'el', 'en')
    assert original == before and len(calls) == 3


def test_prior_copy_recovery_consumes_same_budget(monkeypatch):
    monkeypatch.setattr(ai, 'MAX_TRANSLATION_BATCH_ITEMS', 1)
    first = 'The volunteer opened the red door before the meeting started.'
    original = segments([first, SOURCE[0]])
    before = deepcopy(original)
    calls, _ = install(monkeypatch, [[first], ['Ο εθελοντής άνοιξε την κόκκινη πόρτα πριν αρχίσει η συνάντηση.'], [ACTUAL[0]]])
    with pytest.raises(ai.EnhancementError, match='financial amount or its unit'):
        ai.translate_segments(original, 'el', 'en')
    assert original == before and len(calls) == 3


def test_fragment_never_retried_as_complete_segment(monkeypatch):
    monkeypatch.setattr(ai, 'MAX_TRANSLATION_BATCH_ITEMS', 1)
    text = SOURCE[0] + '\n\n' + SOURCE[1]
    # Lower the byte cap in this test to exercise the real paragraph splitter.
    monkeypatch.setattr(ai, 'MAX_JSON_TRANSLATION_INPUT_BYTES', 130)
    assert list(ai._bilingual_request_fragments(text, 'en', 'el')) == [
        (SOURCE[0] + '\n\n', True), (SOURCE[1], True)]
    original = segments([text])
    before = deepcopy(original)
    calls, _ = install(monkeypatch, [[ACTUAL[0]], [ACTUAL[1]]])
    with pytest.raises(ai.EnhancementError, match='financial amount or its unit'):
        ai.translate_segments(original, 'el', 'en')
    assert original == before and len(calls) == 2


@pytest.mark.parametrize('before,after,valid', [
    ('The transfer is 500 sats.', 'Η μεταφορά είναι 500 s.', False),
    ('The transfer is 500 sats, not 5000 sats. Wait 500 seconds.',
     'Η μεταφορά είναι 500 s. Όχι 5000 sats. Περιμένετε 500 δευτερόλεπτα.', False),
    ('The balance is -500 sats, not 5000 sats.', 'Το υπόλοιπο είναι -500 s. Όχι 5000 sats.', False),
    ('The transfer is 500 sats, not 5000 sats.', 'Η μεταφορά είναι 500 sats, όχι 5000 sats.', True),
])
def test_ambiguous_or_signed_value_not_routed(monkeypatch, before, after, valid):
    calls, _ = install(monkeypatch, [[after]])
    if valid:
        assert ai.translate_segments(segments([before]), 'el', 'en') == segments([after])
    else:
        with pytest.raises(ai.EnhancementError):
            ai.translate_segments(segments([before]), 'el', 'en')
    assert len(calls) == 1
