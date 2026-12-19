"""Hard-switch trial controls: actual source and constructed model replies."""
from copy import deepcopy
import pytest
import enhancements as e
import probe_greek_raw_summary as p
from test_greek_direct_budget import ANSWERS


def answer(index):
    return 'Τίτλος: Τελικές αποφάσεις\n' + '\n'.join('- ' + item for item in ANSWERS[index])


@pytest.mark.parametrize('index', [0, 1])
def test_exact_raw_prompt_and_cleanup(monkeypatch, index):
    case = p.base.cases()[index]
    before, calls = deepcopy(case), []
    def transport(path, request, *, timeout):
        calls.append((path, deepcopy(request), timeout))
        if e.is_ollama_control_request(request):
            return {'done': True, 'done_reason': 'unload'}
        return {'done': True, 'done_reason': 'stop', 'response': answer(index)}
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', 'qwen3:4b')
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_THREADS', '4')
    monkeypatch.setattr(e, 'local_ollama_json', transport)
    result = p.trial(case)
    _, group, prompt, source, _, limit = p.plain.contract(case)
    assert case == before and len(calls) == 2
    path, body, timeout = calls[0]
    assert path == '/api/generate' and timeout == 240
    assert body['prompt'].split('<|im_end|>\n') == [
        '<|im_start|>system\n' + prompt, '<|im_start|>user\n' + e._summary_excerpt(group),
        '<|im_start|>assistant\n<think>\n\n</think>\n\n']
    assert body['raw'] is True and body['think'] is False and 'format' not in body
    assert body['options'] == {'temperature': 0, 'num_ctx': 8192, 'num_predict': 1024, 'num_thread': 4}
    assert calls[1][0] == '/api/chat' and calls[1][2] == 5 and e.is_ollama_control_request(calls[1][1])
    assert len(result['summary']) <= limit and result['key_points'] == ANSWERS[index]
    assert result['chapters'][0]['start'] == case['segments'][0]['start']


@pytest.mark.parametrize('marker', p.MARKERS)
def test_source_control_marker_rejected_before_inference(monkeypatch, marker):
    case = p.base.cases()[1]
    case['segments'][0]['text'] += ' ' + marker
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', 'qwen3:4b')
    monkeypatch.setattr(e, 'local_ollama_json', lambda *args, **kwargs: pytest.fail('unexpected inference'))
    with pytest.raises(ValueError, match='control marker'):
        p.trial(case)


@pytest.mark.parametrize('reply', [
    {'done': True, 'done_reason': 'length', 'response': 'Analysis only'},
    {'done': False, 'done_reason': 'stop', 'response': answer(1)},
    {'done': True, 'done_reason': 'stop', 'response': answer(1), 'thinking': 'Analysis'},
    {'done': True, 'done_reason': 'stop', 'response': '<think>Analysis</think>\n' + answer(1)},
    {'done': True, 'done_reason': 'stop', 'response': 'Analysis only\n' + answer(1)},
    {'done': True, 'done_reason': 'stop', 'message': {'content': answer(1)}},
    None,
])
def test_bad_response_is_rejected_and_unloaded(monkeypatch, reply):
    calls = []
    def transport(path, request, *, timeout):
        calls.append(path)
        if e.is_ollama_control_request(request):
            return {'done': True, 'done_reason': 'unload'}
        return reply
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', 'qwen3:4b')
    monkeypatch.setattr(e, 'local_ollama_json', transport)
    with pytest.raises(e.EnhancementError):
        p.trial(p.base.cases()[1])
    assert calls == ['/api/generate', '/api/chat']


def test_unload_required_even_for_valid_reply(monkeypatch):
    def transport(path, request, *, timeout):
        if e.is_ollama_control_request(request):
            return {'done': False}
        return {'done': True, 'done_reason': 'stop', 'response': answer(1)}
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', 'qwen3:4b')
    monkeypatch.setattr(e, 'local_ollama_json', transport)
    with pytest.raises(e.EnhancementError, match='cleanup'):
        p.trial(p.base.cases()[1])


@pytest.mark.parametrize('template', [None, '', ' '*10, 'a'*65537])
def test_invalid_installed_template_not_admitted(monkeypatch, template):
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', 'qwen3:4b')
    monkeypatch.setattr(e, 'local_ollama_json', lambda *args, **kwargs: {'template': template})
    with pytest.raises(ValueError, match='template'):
        p.inspect_template()


def test_template_diagnostic_and_model_identity(monkeypatch):
    calls = []
    def transport(path, request, *, timeout):
        calls.append((path, request, timeout))
        return {'template': 'actual template', 'details': {'family': 'qwen3'}}
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', 'qwen3:4b')
    monkeypatch.setattr(e, 'local_ollama_json', transport)
    assert p.inspect_template()['template_sha256'] == p.base.sha(b'actual template')
    assert calls == [('/api/show', {'model': 'qwen3:4b'}, 10)]
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', 'other-model')
    with pytest.raises(ValueError, match='pinned Qwen3'):
        p.raw_request(p.base.cases()[0])
    assert len(calls) == 1


@pytest.mark.parametrize('path,body', [('/api/show', {'template': 'actual template'}),
                                     ('/api/generate', {'done': True, 'response': 'text'})])
def test_new_endpoints_use_existing_real_loopback_transport(monkeypatch, path, body):
    import json
    from test_ollama_transport_deadline import send, server
    with server(monkeypatch, lambda sock: sock.sendall(send(json.dumps(body).encode()))):
        assert e.local_ollama_json(path, {'model': 'qwen3:4b'}) == body
