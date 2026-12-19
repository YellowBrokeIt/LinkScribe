"""Source-slot experiment regression controls; synthetic responses, not quality approval."""
from copy import deepcopy
import json
import pytest
import enhancements as e
import probe_greek_instruct_slots as p
from test_greek_source_slots import answer


def identity():
    return {'configured_model': p.MODEL, 'version': {'version': '0.40.12'},
            'model': {'name': p.MODEL, 'digest': p.DIGEST, 'size': 2497293803,
                      'details': {'family': 'qwen3', 'quantization_level': 'Q4_K_M'}}}


def test_exact_digest_and_pins():
    p.verify_runtime(identity())
    value = identity()
    value['model']['digest'] = p.DIGEST[:12] + '0' * 52
    with pytest.raises(ValueError, match='identity'):
        p.verify_runtime(value)
    assert all(p.base.sha((p.base.ROOT / name).read_bytes()) == digest for name, digest in p.SOURCE_PINS.items())


@pytest.mark.parametrize('index', [0, 1])
def test_exact_bounded_source_slots_and_cleanup(monkeypatch, index):
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', p.MODEL)
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_THREADS', '4')
    case = p.base.cases()[index]
    before, calls = deepcopy(case), []
    def transport(path, request, *, timeout):
        calls.append((path, deepcopy(request), timeout))
        if e.is_ollama_control_request(request):
            return {'done': True, 'done_reason': 'unload'}
        return {'done': True, 'done_reason': 'stop', 'message': {'content': json.dumps(answer(index), ensure_ascii=False)}}
    monkeypatch.setattr(e, 'local_ollama_json', transport)
    result = p.trial(case)
    _, _, prompt, schema, source, _ = p.base.request_contract(case)
    assert case == before and calls == [('/api/chat', {'model': p.MODEL, 'stream': False, 'options': p.OPTIONS,
        'format': schema, 'messages': [{'role': 'system', 'content': prompt}, {'role': 'user', 'content': source}]}, 240),
        ('/api/chat', {'model': p.MODEL, 'messages': [], 'stream': False, 'keep_alive': 0}, 5)]
    assert result['key_points'] == [answer(index)[f's{i}'] for i in range(1, 5)]
    assert result['chapters'][0]['start'] == case['segments'][0]['start']


@pytest.mark.parametrize('mutation', ['length', 'thinking', 'tools', 'duplicate', 'missing', 'counts', 'clipped', 'marker', 'plain'])
def test_failed_admission_still_unloads(monkeypatch, mutation):
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', p.MODEL)
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_THREADS', '4')
    fields = answer(0)
    reply = {'done': True, 'done_reason': 'stop', 'message': {'content': ''}}
    if mutation == 'length':
        reply['done_reason'] = 'length'
    elif mutation == 'thinking':
        reply['message']['thinking'] = 'analysis'
    elif mutation == 'tools':
        reply['message']['tool_calls'] = [{}]
    elif mutation == 'missing':
        fields.pop('s4')
    elif mutation == 'counts':
        fields['s4'] = 'Η τελική απόφαση ανακοινώθηκε.'
    elif mutation == 'clipped':
        fields['s4'] = fields['s4'][:-1]
    elif mutation == 'marker':
        fields['chapter_title'] = '<think>Τελικές αποφάσεις</think>'
    content = json.dumps(fields, ensure_ascii=False)
    if mutation == 'duplicate':
        content = content[:-1] + ', "s1": "duplicate"}'
    elif mutation == 'plain':
        content = 'Τίτλος: Δοκιμή\n\n- Δεν είναι JSON.'
    reply['message']['content'] = content
    calls = []
    def transport(path, request, *, timeout):
        calls.append((path, timeout))
        return {'done': True, 'done_reason': 'unload'} if e.is_ollama_control_request(request) else reply
    monkeypatch.setattr(e, 'local_ollama_json', transport)
    with pytest.raises(e.EnhancementError):
        p.trial(p.base.cases()[0])
    assert calls == [('/api/chat', 240), ('/api/chat', 5)]
