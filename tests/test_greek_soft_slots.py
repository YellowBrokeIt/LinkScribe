"""Verify softer decoding does not relax the existing admission contract."""
import json
from copy import deepcopy
import pytest
import enhancements as e
import probe_greek_soft_slots as p
from test_greek_source_slots import answer


@pytest.mark.parametrize('index', [0, 1])
@pytest.mark.parametrize('mutation', ['valid', 'clipped', 'saturated', 'oversized', 'counts', 'missing'])
def test_soft_slot_contract(monkeypatch, index, mutation):
    case = p.base.cases()[index]
    original = deepcopy(case)
    _, _, _, old_schema, old_source, caps = p.base.request_contract(case)
    prompt, schema, source = p.contract(case)
    assert source == old_source
    assert schema['required'] == old_schema['required']
    assert schema['additionalProperties'] is False
    assert schema['properties']['chapter_title'] == old_schema['properties']['chapter_title']
    assert all(schema['properties'][key] == {'type': 'string'} for key in caps)
    assert all(f'{key}: {cap - 1}' in prompt for key, cap in caps.items())
    fields = answer(index)
    if mutation == 'clipped':
        fields['s1'] = fields['s1'][:-1]
    elif mutation in ('saturated', 'oversized'):
        fields['s1'] = 'α' * (caps['s1'] - 1 + (mutation == 'oversized')) + '.'
    elif mutation == 'counts':
        fields['s4'] = 'Η τελική απόφαση ανακοινώθηκε.'
    elif mutation == 'missing':
        fields.pop('s4')
    calls = []
    def transport(path, request, *, timeout):
        calls.append((path, deepcopy(request), timeout))
        if e.is_ollama_control_request(request):
            return {'done': True, 'done_reason': 'unload'}
        return {'done': True, 'done_reason': 'stop', 'message': {'content': json.dumps(fields, ensure_ascii=False)}}
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', 'unit-model')
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_THREADS', '4')
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_RETAIN_MODELS', raising=False)
    monkeypatch.setattr(e, 'local_ollama_json', transport)
    if mutation == 'valid':
        assert p.trial(case) == p.base.validate(case, fields)
    else:
        with pytest.raises(e.EnhancementError):
            p.trial(case)
    assert case == original and len(calls) == 2
    path, body, timeout = calls[0]
    assert path == '/api/chat' and timeout == 240
    assert body['messages'] == [{'role': 'system', 'content': prompt}, {'role': 'user', 'content': source}]
    assert body['format'] == schema and body['options'] == {'temperature': 0, 'num_ctx': 8192, 'num_predict': 1024, 'num_thread': 4}
    assert calls[1][2] == 5 and e.is_ollama_control_request(calls[1][1])
