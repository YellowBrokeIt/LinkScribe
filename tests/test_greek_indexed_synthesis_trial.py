from copy import deepcopy
import json
import pytest
import enhancements as e
import probe_greek_indexed_synthesis as probe

GOOD = {'sentences': ['Η παρουσίαση θα γίνει στις 3 Νοεμβρίου στις 17:30.',
                      'Για 54 εικόνες υπάρχει άδεια, για 6 άρνηση και για 12 εκκρεμεί απάντηση.',
                      'Δεν είχε γίνει πληρωμή.'], 'summary_ids': [1, 2], 'key_points': [2, 3]}


def test_exact_ledger_and_native_transport_contract(monkeypatch):
    calls = []
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', 'qwen3:4b')
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_THREADS', '4')
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_RETAIN_MODELS', raising=False)
    def reply(path, payload, timeout):
        calls.append(deepcopy(payload))
        if e.is_ollama_control_request(payload):
            return {'done': True, 'done_reason': 'unload'}
        return {'done': True, 'message': {'content': json.dumps(GOOD)}}
    monkeypatch.setattr(e, 'local_ollama_json', reply)
    result = probe.trial(probe.ledger())
    assert len(probe.ledger().encode()) == 3140
    assert calls[0]['messages'][1]['content'] == probe.ledger()
    assert calls[0]['format'] == probe.schema()
    assert calls[0]['options']['num_predict'] == 1024
    assert len(calls) == 2 and e.is_ollama_control_request(calls[1])
    assert result['summary'] == ' '.join(GOOD['sentences'][:2])
    assert result['key_points'] == GOOD['sentences'][1:]


@pytest.mark.parametrize('change', ['missing', 'boolean', 'outside', 'duplicate', 'unused', 'clipped',
                                    'same_fact', 'extra_field', 'long_fact', 'long_summary', 'placeholder'])
def test_bad_model_reply_is_rejected(change):
    reply = deepcopy(GOOD)
    if change == 'missing': reply.pop('summary_ids')
    if change == 'boolean': reply['summary_ids'] = [True, 2]
    if change == 'outside': reply['key_points'] = [4]
    if change == 'duplicate': reply['key_points'] = [2, 2, 3]
    if change == 'unused': reply['key_points'] = [2]
    if change == 'clipped': reply['sentences'][2] = 'Δεν είχε γίνει πληρω'
    if change == 'same_fact': reply['sentences'][2] = reply['sentences'][1]
    if change == 'extra_field': reply['summary'] = 'Επιπλέον.'
    if change == 'long_fact': reply['sentences'][2] = 'Α' * 159 + '.'
    if change == 'long_summary':
        reply['sentences'] = [(f'Η ομάδα {i} ' + 'έλεγξε το αρχείο και τις άδειες. ' * 4).strip() for i in range(1, 5)]
        reply['summary_ids'] = [1, 2, 3, 4]
        reply['key_points'] = [1, 2]
    if change == 'placeholder': reply['sentences'][2] = 'A concise factual summary of the transcript in English, at most 8 key points.'
    with pytest.raises(e.EnhancementError):
        probe.project(reply)
