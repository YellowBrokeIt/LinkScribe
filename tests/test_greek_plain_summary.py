"""Plain protocol controls use constructed replies, not model inference."""
from copy import deepcopy
import pytest
import enhancements as e
import probe_greek_plain_summary as p
from test_greek_direct_budget import ANSWERS


def answer(index):
    return 'Τίτλος: Τελικές αποφάσεις\n' + '\n'.join('- ' + item for item in ANSWERS[index])


@pytest.mark.parametrize('index', [0, 1])
def test_exact_source_plain_request_and_cleanup(monkeypatch, index):
    case = p.base.cases()[index]
    before, calls = deepcopy(case), []
    def transport(path, request, *, timeout):
        calls.append((path, deepcopy(request), timeout))
        if e.is_ollama_control_request(request):
            return {'done': True, 'done_reason': 'unload'}
        return {'done': True, 'done_reason': 'stop', 'message': {'content': answer(index)}}
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', 'qwen3:4b')
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_THREADS', '4')
    monkeypatch.setattr(e, 'local_ollama_json', transport)
    saved = p.trial(case)
    speech, group, prompt, source, count, limit = p.contract(case)
    assert case == before and len(calls) == 2
    path, body, timeout = calls[0]
    assert path == '/api/chat' and timeout == 240
    assert body['messages'][1]['content'] == e._summary_excerpt(group) == source
    assert body['messages'][0]['content'] == prompt + '\n/no_think'
    assert len(body['messages'][0]['content'].encode('utf-8')) <= 1800
    assert 'format' not in body and body['think'] is False
    assert body['options'] == {'temperature': 0, 'num_ctx': 8192, 'num_predict': 1024, 'num_thread': 4}
    assert calls[1][2] == 5 and e.is_ollama_control_request(calls[1][1])
    assert len(saved['summary']) <= limit and saved['key_points'] == ANSWERS[index]
    assert saved['chapters'][0]['start'] == case['segments'][0]['start']


@pytest.mark.parametrize('mutation', ['json', 'fence', 'empty_title', 'fragment', 'duplicate',
                                      'count', 'overlong', 'source_copy', 'foreign_script', 'surrogate', 'too_many'])
def test_reject_malformed_or_unsafe_reply(mutation):
    case = p.base.cases()[1]
    lines = answer(1).splitlines()
    if mutation == 'json': lines = ['{"summary": "Τίτλος"}']
    elif mutation == 'fence': lines = ['```', *lines, '```']
    elif mutation == 'empty_title': lines[0] = 'Τίτλος: '
    elif mutation == 'fragment': lines[1] = '- Ατελής φράση'
    elif mutation == 'duplicate': lines[2] = lines[1]
    elif mutation == 'count': lines[2] = '- Τρεις συναντήσεις επιβεβαιώθηκαν.'
    elif mutation == 'overlong': lines = [lines[0], *('- ' + c * 220 + '.' for c in 'αβγδ')]
    elif mutation == 'source_copy': lines = [lines[0], *('- ' + s['text'] for s in case['segments'])]
    elif mutation == 'foreign_script': lines[1] += ' 漢字。'
    elif mutation == 'surrogate': lines[1] += '\ud800'
    elif mutation == 'too_many': lines.extend(['- Επιπλέον πρόταση.'] * 8)
    with pytest.raises(e.EnhancementError):
        p.validate(case, '\n'.join(lines))


@pytest.mark.parametrize('done, reason, cleanup', [(False, 'stop', True), (True, 'length', True), (True, 'stop', False)])
def test_incomplete_or_unclean_response_not_returned(monkeypatch, done, reason, cleanup):
    calls = []
    def transport(path, request, *, timeout):
        calls.append(request)
        if e.is_ollama_control_request(request):
            return {'done': cleanup, 'done_reason': 'unload'}
        return {'done': done, 'done_reason': reason, 'message': {'content': answer(1)}}
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', 'qwen3:4b')
    monkeypatch.setattr(e, 'local_ollama_json', transport)
    with pytest.raises(e.EnhancementError):
        p.trial(p.base.cases()[1])
    assert len(calls) == 2 and e.is_ollama_control_request(calls[-1])


@pytest.mark.parametrize('message, reason, error', [
    ({'content': 'Analysis only'}, 'length', 'exhausted its unchanged 1024-token'),
    ({'content': answer(1), 'thinking': 'Analysis'}, 'stop', 'separate thinking field'),
    (None, 'stop', 'did not return a message'),
    ({'content': 'Analysis only\n' + answer(1)}, 'stop', 'line protocol'),
])
def test_reasoning_or_token_exhaustion_cannot_be_promoted(monkeypatch, message, reason, error):
    calls = []
    def transport(path, request, *, timeout):
        calls.append(request)
        if e.is_ollama_control_request(request):
            return {'done': True, 'done_reason': 'unload'}
        return {'done': True, 'done_reason': reason, 'message': message, 'eval_count': 1024}
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', 'qwen3:4b')
    monkeypatch.setattr(e, 'local_ollama_json', transport)
    with pytest.raises(e.EnhancementError, match=error):
        p.trial(p.base.cases()[1])
    assert len(calls) == 2 and e.is_ollama_control_request(calls[-1])


@pytest.mark.parametrize('marker', ['/think', '/no_think'])
def test_source_mode_marker_is_not_an_instruction(monkeypatch, marker):
    case = p.base.cases()[1]
    case['segments'][0]['text'] += ' ' + marker
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', 'qwen3:4b')
    monkeypatch.setattr(e, 'local_ollama_json', lambda *args, **kwargs: pytest.fail('unexpected inference'))
    with pytest.raises(ValueError, match='mode marker'):
        p.trial(case)


def test_wrong_model_not_sent_qwen_control(monkeypatch):
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', 'other-model')
    monkeypatch.setattr(e, 'local_ollama_json', lambda *args, **kwargs: pytest.fail('unexpected inference'))
    with pytest.raises(ValueError, match='pinned Qwen3'):
        p.trial(p.base.cases()[1])
