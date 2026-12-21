"""Transport simulation of the isolated native probe, not fresh inference."""
from copy import deepcopy
import json

import pytest
import enhancements as ai
import probe_permission_raw_native as probe


@pytest.mark.parametrize('bad', [False, True])
def test_probe_replays_exact_prefix_and_checks_actual_wrapped_reply(monkeypatch, bad):
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', 'qwen3:4b')
    monkeypatch.setenv('LINKSCRIBE_TRANSLATION_BACKEND', 'ollama')
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_THREADS', '4')
    monkeypatch.delenv('LINKSCRIBE_TRANSLATION_MODEL', raising=False)
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_RETAIN_MODELS', raising=False)
    reply = (deepcopy(probe.CAPTURE['reply']) if bad else {'translations':
        ai._complete_declarative_parts(probe.CASE['reference_translations'][0].split('\n\n')[-2], 'el')[0]})

    def transport(path, payload=None, timeout=1.5):
        assert path == '/api/chat'
        if ai.is_ollama_control_request(payload):
            return {'done': True, 'done_reason': 'unload'}
        return {'done': True, 'done_reason': 'stop', 'message': {'content': json.dumps(reply)}}

    monkeypatch.setattr(ai, 'local_ollama_json', transport)
    report = {}
    accepted = probe.run_probe(report, lambda: None)
    assert accepted is not bad, report
    assert report['replayed_prefix'] == 7 and report['inference_requests'] == 1
    assert report['source_unchanged'] and report['cleanup_confirmed']
    assert report['semantic_quality'] == 'unreviewed'
    assert report['pipeline_calls'] == (8 if bad else 9)
    request = next(q['request'] for q in report['requests'] if q['kind'] == 'inference')
    modified = deepcopy(request)
    modified['options']['num_predict'] += 1
    with pytest.raises(ValueError, match='differs'):
        probe.verify_request(modified)
