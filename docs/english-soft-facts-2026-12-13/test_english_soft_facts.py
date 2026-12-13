"""Controlled trial tests, including the actual retained failing response."""
from copy import deepcopy
import json

import enhancements as e
import probe_english_soft_facts as p
import pytest
from test_english_summary_fact_saturation import FACTS, TITLE


def test_exact_request_and_single_native_grammar_change():
    old = p.parent_request()
    new = p.trial_request()
    assert p.digest(old) == p.REQUEST_SHA
    new['format']['properties']['notes']['items'] = deepcopy(old['format']['properties']['notes']['items'])
    assert new == old


@pytest.mark.parametrize('notes', [FACTS, FACTS[:2], [FACTS[-1]], ['x' * 138 + '.'],
                                  ['x' * 137 + '.'], ['unfinished and'], ['Same.', 'same!'],
                                  ['.'], [], ['One.'] * 4])
def test_invalid_facts_never_admitted(notes):
    with pytest.raises(e.EnhancementError):
        p.validate(p.parent_request()['messages'][1]['content'], {'notes': notes, 'chapter_title': TITLE})


def test_native_transport_replay_and_unload(monkeypatch):
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', p.MODEL)
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_SUMMARY_MODEL', raising=False)
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_THREADS', '4')
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_RETAIN_MODELS', raising=False)
    events = []
    reply = {'notes': FACTS, 'chapter_title': TITLE}

    def transport(path, request, *, timeout):
        events.append(deepcopy(request))
        assert path == '/api/chat'
        if e.is_ollama_control_request(request):
            return {'done': True, 'done_reason': 'unload'}
        assert request == p.trial_request() and timeout == 240
        return {'done': True, 'done_reason': 'stop', 'message': {'content': json.dumps(reply)}}

    monkeypatch.setattr(e, 'local_ollama_json', transport)
    with pytest.raises(e.EnhancementError, match='unexpected writing system'):
        p.trial()
    assert len(events) == 2 and e.is_ollama_control_request(events[1])
    events.clear()
    reply['notes'] = ['The €146.20 estimate was unaccepted and no money had been paid.',
                      'East Hall and 14 September were provisional.']
    assert p.trial()['notes'] == ' '.join(reply['notes'])
    assert len(events) == 2 and e.is_ollama_control_request(events[1])
