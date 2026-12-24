"""Partial copied prose must not be silently saved as a complete translation."""
from copy import deepcopy
import json
import pytest
import enhancements as ai

EN = 'The delivery has not arrived and the customer is still waiting for the package.'
EL = 'Η παράδοση δεν έχει φτάσει και ο πελάτης περιμένει ακόμη το δέμα.'

@pytest.fixture(autouse=True)
def clean_settings(monkeypatch):
    for key in ('LINKSCRIBE_TRANSLATION_MODEL', 'LINKSCRIBE_TRANSLATION_BACKEND',
                'LINKSCRIBE_OLLAMA_MODEL', 'LINKSCRIBE_OLLAMA_RETAIN_MODELS'):
        monkeypatch.delenv(key, raising=False)


def segments(texts):
    return [{'start': i, 'end': i + 1, 'speaker': 'Speaker 1', 'text': text}
            for i, text in enumerate(texts)]


def install(monkeypatch, replies):
    calls = []
    replies = iter(replies)
    def respond(payload):
        calls.append(deepcopy(payload))
        return {'translations': next(replies)}
    monkeypatch.setattr(ai, '_ollama', respond)
    return calls


@pytest.mark.parametrize('source,target,original,translated,first,first_result', [
    ('en', 'el', EN, EL, 'Hello.', 'Γεια.'),
    ('el', 'en', EL, EN, 'Γεια.', 'Hello.'),
])
def test_only_copied_entry_retried(monkeypatch, source, target, original, translated, first, first_result):
    inputs = segments([first, original, 'Anna'])
    before = deepcopy(inputs)
    calls = install(monkeypatch, [[first_result, original, 'Anna'], [translated]])
    assert ai.translate_segments(inputs, target, source) == segments([first_result, translated, 'Anna'])
    assert inputs == before and len(calls) == 2
    for payload, count in zip(calls, (3, 1)):
        spec = payload['response_schema']['properties']['translations']
        assert spec['minItems'] == spec['maxItems'] == count
    assert json.loads(calls[1]['messages'][1]['content'].split('JSON input: ', 1)[1]) == [{'id': 0, 'text': original}]


def test_second_partial_copy_stops_without_another_retry(monkeypatch):
    monkeypatch.setattr(ai, 'MAX_TRANSLATION_BATCH_ITEMS', 2)
    inputs = segments(['Hello.', EN, 'Hello.', EN])
    before = deepcopy(inputs)
    calls = install(monkeypatch, [['Γεια.', EN], [EL], ['Γεια.', EN]])
    with pytest.raises(ai.EnhancementError, match='unchanged'):
        ai.translate_segments(inputs, 'el', 'en')
    assert len(calls) == 3 and inputs == before


def test_unchanged_retry_is_rejected(monkeypatch):
    inputs = segments(['Hello.', EN])
    calls = install(monkeypatch, [['Γεια.', EN], [EN]])
    with pytest.raises(ai.EnhancementError, match='unchanged'):
        ai.translate_segments(inputs, 'el', 'en')
    assert len(calls) == 2


@pytest.mark.parametrize('backend', ['plain', 'marian'])
def test_other_backends_reject_partial_copy(monkeypatch, backend):
    inputs = segments(['Hello.', EN])
    before = deepcopy(inputs)
    if backend == 'plain':
        monkeypatch.setenv('LINKSCRIBE_TRANSLATION_MODEL', 'linkscribe-hy-mt3:7b')
        monkeypatch.setattr(ai, '_translate_plain_fragment', lambda text, *_: 'Γεια.' if text == 'Hello.' else text)
    else:
        import marian_translation
        monkeypatch.setenv('LINKSCRIBE_TRANSLATION_BACKEND', 'marian')
        monkeypatch.setattr(marian_translation, 'translate_segments', lambda *_: segments(['Γεια.', EN]))
    with pytest.raises(ai.EnhancementError, match='unchanged'):
        ai.translate_segments(inputs, 'el', 'en')
    assert inputs == before


def test_legitimate_unchanged_entries_preserved(monkeypatch):
    inputs = segments(['Hello.', EL, 'Anna', '42', 'Bitcoin'])
    expected = segments(['Γεια.', EL, 'Anna', '42', 'Bitcoin'])
    calls = install(monkeypatch, [[item['text'] for item in expected]])
    assert ai.translate_segments(inputs, 'el', 'en') == expected
    assert len(calls) == 1


def test_multiple_copied_entries_recovered_in_order(monkeypatch):
    other = 'The meeting was postponed because the office was closed for the whole afternoon.'
    other_el = 'Η συνάντηση αναβλήθηκε επειδή το γραφείο ήταν κλειστό όλο το απόγευμα.'
    inputs = segments([EN, 'Hello.', other])
    calls = install(monkeypatch, [[EN, 'Γεια.', other], [EL, other_el]])
    assert ai.translate_segments(inputs, 'el', 'en') == segments([EL, 'Γεια.', other_el])
    assert len(calls) == 2
    assert json.loads(calls[1]['messages'][1]['content'].split('JSON input: ', 1)[1]) == [{'id': 0, 'text': EN}, {'id': 1, 'text': other}]


def test_partial_financial_recovery_retains_strict_marker_ledger(monkeypatch):
    original = 'The receipt shows €12.50 for the items and the separate transfer is 5000 sats.'
    translated = 'Η απόδειξη δείχνει €12,50 για τα είδη και η ξεχωριστή μεταφορά είναι 5000 sats.'
    inputs = segments(['Hello.', original])
    calls = install(monkeypatch, [['Γεια.', original], ['Η απόδειξη δείχνει [[LSAMT_A]] για τα είδη και η ξεχωριστή μεταφορά είναι [[LSAMT_B]].']])
    assert ai.translate_segments(inputs, 'el', 'en') == segments(['Γεια.', translated])
    assert len(calls) == 2
    assert '[[LSAMT_A]]' in calls[1]['messages'][1]['content']


def test_wrong_subset_count_does_not_overwrite_initial_entries(monkeypatch):
    inputs = segments(['Hello.', EN])
    before = deepcopy(inputs)
    calls = install(monkeypatch, [['Γεια.', EN], [EL, 'Γεια.']])
    with pytest.raises(ai.EnhancementError, match='expected number'):
        ai.translate_segments(inputs, 'el', 'en')
    assert len(calls) == 2 and inputs == before


def test_partial_recovery_still_rejects_changed_numeric_values(monkeypatch):
    original = EN + ' It was ordered 12 days ago.'
    inputs = segments(['Hello.', original])
    calls = install(monkeypatch, [['Γεια.', original], [EL + ' Παραγγέλθηκε πριν από 21 ημέρες.']])
    with pytest.raises(ai.EnhancementError, match='numeric value'):
        ai.translate_segments(inputs, 'el', 'en')
    assert len(calls) == 2


def test_real_transport_partial_retry_retains_limits_and_unloads(monkeypatch):
    calls = []
    replies = iter([['Γεια.', EN], [EL]])
    def transport(path, payload=None, timeout=1.5):
        assert path == '/api/chat'
        calls.append((deepcopy(payload), timeout))
        if ai.is_ollama_control_request(payload):
            return {'done': True, 'done_reason': 'unload'}
        return {'done': True, 'done_reason': 'stop', 'message': {'content': json.dumps({'translations': next(replies)})}}
    monkeypatch.setattr(ai, 'local_ollama_json', transport)
    assert ai.translate_segments(segments(['Hello.', EN]), 'el', 'en') == segments(['Γεια.', EL])
    assert len(calls) == 3
    first, second = calls[0][0], calls[1][0]
    for key in ('model', 'options', 'think', 'stream'):
        assert first[key] == second[key]
    assert first['options']['num_predict'] == 2048 and calls[0][1] == calls[1][1] == 240
    assert ai.is_ollama_control_request(calls[2][0]) and calls[2][1] == 5
