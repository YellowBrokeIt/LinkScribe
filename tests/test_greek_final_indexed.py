"""Focused controls for the isolated final-only experiment."""
from copy import deepcopy
import json
import pytest
import enhancements as e
import probe_greek_final_indexed as p

GOOD = {'sentences': ['Η παρουσίαση εκκρεμεί.', 'Εγκρίθηκαν 54 φωτογραφίες.',
                      'Για 12 δεν είχε δοθεί απάντηση.'],
        'summary': [1, 2], 'key_points': [2, 3]}


def test_exact_capture_and_projection():
    notes = p.captured_notes()
    assert len(notes.encode()) == 3182
    assert p.project(GOOD, notes) == {'summary': 'Η παρουσίαση εκκρεμεί. Εγκρίθηκαν 54 φωτογραφίες.',
                                      'key_points': GOOD['sentences'][1:], 'chapters': []}


@pytest.mark.parametrize('change', [
    {'summary': [True, 2]}, {'summary': [1, 1]}, {'key_points': [0, 3]},
    {'key_points': [2, 4]}, {'key_points': [2]}, {'summary': []}, {'extra': 1},
    {'sentences': ['Ατελής', *GOOD['sentences'][1:]]},
    {'sentences': ['α' * 158 + '.', *GOOD['sentences'][1:]]},
    {'sentences': ['Αρχείο 中.', *GOOD['sentences'][1:]]},
    {'sentences': [GOOD['sentences'][1], *GOOD['sentences'][1:]]},
    {'sentences': ['Αρχείο\nεκκρεμεί.', *GOOD['sentences'][1:]]},
])
def test_rejects_bad_response(change):
    with pytest.raises(e.EnhancementError):
        p.project({**GOOD, **change}, p.captured_notes())


def test_rejects_oversized_join():
    words = ['Αρχείο ', 'Φωτογραφία ', 'Συνάντηση ']
    sentences = [w + 'α' * (145 - len(w)) + '.' for w in words]
    for sentence in sentences:
        e._validate_greek_compact_synthesis({'summary': sentence, 'key_points': [sentence]})
    with pytest.raises(e.EnhancementError):
        p.project({'sentences': sentences, 'summary': [1, 2, 3], 'key_points': [1]}, p.captured_notes())


def test_one_bounded_request(monkeypatch):
    calls = []
    def respond(system, text, **kwargs):
        calls.append((system, text, kwargs))
        return deepcopy(GOOD)
    monkeypatch.setattr(e, '_summary_call', respond)
    assert p.trial()['key_points'] == GOOD['sentences'][1:]
    assert calls == [(p.PROMPT, p.captured_notes(), {'response_schema': p.schema(), 'num_predict': 1024})]


def test_transport_and_cleanup(monkeypatch):
    events = []
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', 'qwen3:4b')
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_RETAIN_MODELS', raising=False)
    def transport(path, request, *, timeout):
        events.append((path, deepcopy(request), timeout))
        if e.is_ollama_control_request(request):
            return {'done': True, 'done_reason': 'unload'}
        return {'done': True, 'done_reason': 'stop', 'message': {'content': json.dumps(GOOD)}}
    monkeypatch.setattr(e, 'local_ollama_json', transport)
    assert p.trial()['key_points'] == GOOD['sentences'][1:]
    assert len(events) == 2
    path, request, timeout = events[0]
    assert path == '/api/chat' and timeout == 240
    assert request['messages'] == [{'role': 'system', 'content': p.PROMPT},
                                   {'role': 'user', 'content': p.captured_notes()}]
    assert request['format'] == p.schema() and request['options']['num_predict'] == 1024
    assert events[1][2] == 5 and e.is_ollama_control_request(events[1][1])
