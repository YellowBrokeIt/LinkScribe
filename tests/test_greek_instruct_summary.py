"""Actual source and synthetic transport controls for the Instruct trial."""
from copy import deepcopy
import pytest
import enhancements as e
import probe_greek_instruct_summary as p
from test_greek_direct_budget import ANSWERS


def answer(index):
    return 'Τίτλος: Τελικές αποφάσεις\n' + '\n'.join('- ' + item for item in ANSWERS[index])


def identity():
    return {'configured_model': p.MODEL, 'version': {'version': '0.40.12'},
            'model': {'name': p.MODEL, 'digest': p.DIGEST_PREFIX + '0' * 52, 'size': 2500000000,
                      'details': {'family': 'qwen3', 'quantization_level': 'Q4_K_M'}}}


def test_model_identity():
    assert p.verify_runtime(identity()) == p.DIGEST_PREFIX + '0' * 52


@pytest.mark.parametrize('bad', ['name', 'tag', 'digest', 'short_digest', 'version', 'size', 'family', 'quantization'])
def test_wrong_model_rejected(bad):
    value = identity()
    if bad == 'name':
        value['model']['name'] = 'qwen3:4b'
    elif bad == 'tag':
        value['configured_model'] = 'qwen3:4b'
    elif bad == 'digest':
        value['model']['digest'] = p.base.MODEL_DIGEST
    elif bad == 'short_digest':
        value['model']['digest'] = p.DIGEST_PREFIX
    elif bad == 'version':
        value['version']['version'] = '0.0.0'
    elif bad == 'size':
        value['model']['size'] = 3000000001
    elif bad == 'family':
        value['model']['details']['family'] = 'other'
    else:
        value['model']['details']['quantization_level'] = 'Q8_0'
    with pytest.raises(ValueError, match='identity'):
        p.verify_runtime(value)


@pytest.fixture(autouse=True)
def settings(monkeypatch):
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', p.MODEL)
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_THREADS', '4')


@pytest.mark.parametrize('index', [0, 1])
def test_exact_request_and_projection(monkeypatch, index):
    case = p.base.cases()[index]
    before, calls = deepcopy(case), []
    def transport(path, request, *, timeout):
        calls.append((path, deepcopy(request), timeout))
        if e.is_ollama_control_request(request):
            return {'done': True, 'done_reason': 'unload'}
        return {'done': True, 'done_reason': 'stop', 'message': {'content': answer(index)}}
    monkeypatch.setattr(e, 'local_ollama_json', transport)
    result = p.trial(case)
    _, _, prompt, source, _, limit = p.plain.contract(case)
    assert case == before and len(calls) == 2
    assert calls[0] == ('/api/chat', {'model': p.MODEL, 'stream': False, 'options': p.OPTIONS,
        'messages': [{'role': 'system', 'content': prompt}, {'role': 'user', 'content': source}]}, 240)
    assert calls[1] == ('/api/chat', {'model': p.MODEL, 'messages': [], 'stream': False, 'keep_alive': 0}, 5)
    assert len(result['summary']) <= limit and result['key_points'] == ANSWERS[index]
    assert result['chapters'][0]['start'] == case['segments'][0]['start']


@pytest.mark.parametrize('reply', [None, {'done': True, 'done_reason': 'length', 'message': {'content': answer(1)}},
    {'done': False, 'done_reason': 'stop', 'message': {'content': answer(1)}},
    {'done': True, 'done_reason': 'stop', 'message': {'thinking': 'Analysis', 'content': answer(1)}},
    {'done': True, 'done_reason': 'stop', 'message': {'tool_calls': [{}], 'content': answer(1)}},
    {'done': True, 'done_reason': 'stop', 'message': {'content': '<think>Analysis</think>\n' + answer(1)}},
    {'done': True, 'done_reason': 'stop', 'message': {'content': 'Analysis\n' + answer(1)}},
    {'done': True, 'done_reason': 'stop', 'message': {'content': 'Τίτλος: Λάθος\n- Δεν υπάρχουν στοιχεία.'}},
    {'done': True, 'done_reason': 'stop', 'response': answer(1)}])
def test_bad_reply_rejected_and_unloaded(monkeypatch, reply):
    calls = []
    def transport(path, request, *, timeout):
        calls.append((path, timeout))
        if e.is_ollama_control_request(request):
            return {'done': True, 'done_reason': 'unload'}
        return reply
    monkeypatch.setattr(e, 'local_ollama_json', transport)
    with pytest.raises(e.EnhancementError):
        p.trial(p.base.cases()[1])
    assert calls == [('/api/chat', 240), ('/api/chat', 5)]


def test_unload_required(monkeypatch):
    def transport(path, request, *, timeout):
        if e.is_ollama_control_request(request):
            return {'done': False}
        return {'done': True, 'done_reason': 'stop', 'message': {'content': answer(1)}}
    monkeypatch.setattr(e, 'local_ollama_json', transport)
    with pytest.raises(e.EnhancementError, match='cleanup'):
        p.trial(p.base.cases()[1])


@pytest.mark.parametrize('bad', ['model', 'threads', 'marker'])
def test_bad_request_never_sent(monkeypatch, bad):
    case = p.base.cases()[1]
    if bad == 'model':
        monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', 'qwen3:4b')
    elif bad == 'threads':
        monkeypatch.setenv('LINKSCRIBE_OLLAMA_THREADS', '8')
    else:
        case['segments'][0]['text'] += ' <think>'
    monkeypatch.setattr(e, 'local_ollama_json', lambda *args, **kwargs: pytest.fail('unexpected inference'))
    with pytest.raises(ValueError):
        p.trial(case)


def test_dependency_pins():
    assert all(p.base.sha((p.base.ROOT / name).read_bytes()) == digest for name, digest in p.SOURCE_PINS.items())
