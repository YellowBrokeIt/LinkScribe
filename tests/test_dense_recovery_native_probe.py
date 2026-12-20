"""Local transport controls for the explicitly separate native probe."""
import json
import enhancements as ai
import pytest
from probe_dense_recovery_native import run_probe
from test_translation_surplus_number_recovery import CASE, split_reference
from test_translation_counted_objects import ACTUAL as COUNTED_ACTUAL


@pytest.mark.parametrize('mode,expected', [('valid', True), ('length', False), ('wrong_count', False), ('counted_action', False), ('config_drift', False)])
def test_probe_uses_one_bound_request_and_preserves_source(monkeypatch, mode, expected):
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', 'qwen3:4b')
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_THREADS', '5' if mode == 'config_drift' else '4')
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_RETAIN_MODELS', raising=False)
    monkeypatch.setattr(ai, 'translation_backend', lambda: 'ollama')
    monkeypatch.setattr(ai, 'translation_profile', lambda: 'json')
    sent = []

    def transport(path, payload=None, timeout=1.5):
        sent.append(payload)
        if ai.is_ollama_control_request(payload):
            return {'done': True, 'done_reason': 'unload'}
        reference = CASE['reference_translations'][0].split('\n\n')[0]
        if mode == 'wrong_count':
            reference = reference.replace('42', '43')
        translations = COUNTED_ACTUAL if mode == 'counted_action' else split_reference(reference)
        return {'done': True, 'done_reason': 'length' if mode == 'length' else 'stop',
                'message': {'content': json.dumps({'translations': translations})}}

    monkeypatch.setattr(ai, 'local_ollama_json', transport)
    report = {}
    assert run_probe(report, lambda: None) is expected
    assert report['source_unchanged'] and report['initial_reply_replayed']
    assert report['semantic_quality'] == 'unreviewed'
    if mode == 'counted_action':
        assert 'counting objects into a speech act' in report['error']['message']
    assert report['inference_requests'] == (0 if mode == 'config_drift' else 1)
    assert report['cleanup_confirmed'] is True
    assert len(sent) == (1 if mode == 'config_drift' else 2)
