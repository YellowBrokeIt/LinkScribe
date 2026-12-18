import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import probe_eurollm_translation as p


@pytest.fixture
def controlled(monkeypatch):
    monkeypatch.setenv('LINKSCRIBE_TRANSLATION_MODEL', p.MODEL)
    monkeypatch.setenv('LINKSCRIBE_TRANSLATION_BACKEND', 'ollama')
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_THREADS', '4')
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_RETAIN_MODELS', raising=False)
    monkeypatch.setattr(p, 'runtime_identity', lambda: {'model': {'digest': 'controlled'}})
    class Sampler:
        def __init__(self, pid): assert pid == 42
        def start(self): pass
        def stop(self): pass
        def verify_endpoint(self, url): assert 'localhost' in url or '127.0.0.1' in url
        def snapshot(self): return {'measurement_complete': True,
            'peak_rss_sample': {'rss_bytes': p.BUDGET * 1024**2}}
    monkeypatch.setattr(p, 'ProcessMemory', Sampler)
    def evaluate(corpus, output, case_ids, fail_on_review):
        assert corpus == p.DEFAULT_CORPUS and case_ids == p.CASES and fail_on_review
        assert p.enhancements.ollama_inference_options()['num_ctx'] == 4096
        report = {'complete': True, 'counts': {'pass': len(case_ids)}}
        output.write_text(json.dumps(report))
        return report, 0
    monkeypatch.setattr(p, 'evaluate', evaluate)
    return Sampler


@pytest.mark.parametrize('defect', ['none', 'over_budget', 'incomplete', 'model_changed', 'review'])
def test_probe_retains_evidence_and_never_approves_semantics(tmp_path, monkeypatch, controlled, defect):
    if defect == 'over_budget':
        monkeypatch.setattr(controlled, 'snapshot', lambda self: {'measurement_complete': True,
            'peak_rss_sample': {'rss_bytes': p.BUDGET * 1024**2 + 1}})
    elif defect == 'incomplete':
        monkeypatch.setattr(controlled, 'snapshot', lambda self: {'measurement_complete': False})
    elif defect == 'model_changed':
        identities = iter([{'digest': 'before'}, {'digest': 'after'}])
        monkeypatch.setattr(p, 'runtime_identity', lambda: next(identities))
    elif defect == 'review':
        original = p.evaluate
        monkeypatch.setattr(p, 'evaluate', lambda *a, **kw: (original(*a, **kw)[0], 1))
    original_options = p.enhancements.ollama_inference_options
    output, memory = tmp_path / 'translation.json', tmp_path / 'memory.json'
    assert p.run(42, output, memory) == int(defect != 'none')
    result = json.loads(memory.read_text())
    assert result['passed'] is (defect == 'none')
    assert result['semantic_quality'] == 'unreviewed' and not result['whole_machine_fit_approved']
    assert result['source_unchanged'] and result['translation_sha256'] == p.file_sha(output)
    assert p.enhancements.ollama_inference_options is original_options


def test_wrong_model_and_existing_evidence_are_rejected(tmp_path, monkeypatch, controlled):
    output, memory = tmp_path / 'translation.json', tmp_path / 'memory.json'
    monkeypatch.setenv('LINKSCRIBE_TRANSLATION_MODEL', 'qwen3:4b')
    with pytest.raises(ValueError, match='isolated'):
        p.run(42, output, memory)
    output.write_text('keep')
    with pytest.raises(ValueError, match='new evidence'):
        p.run(42, output, memory)
    assert output.read_text() == 'keep'


@pytest.mark.parametrize('source,target,text,reply', [
    ('en', 'el', 'Good morning', 'Καλημέρα'),
    ('el', 'en', 'Καλημέρα', 'Good morning'),
])
def test_plain_protocol_uses_real_translation_path(monkeypatch, controlled, source, target, text, reply):
    ai = p.enhancements
    calls = []
    def respond(path, payload, timeout):
        if ai.is_ollama_control_request(payload):
            return {'done': True, 'done_reason': 'unload'}
        calls.append(payload)
        return {'done': True, 'message': {'content': reply}}
    monkeypatch.setattr(ai, 'local_ollama_json', respond)
    original = ai.translation_profile
    original_fragment = ai._translate_plain_fragment
    record = {'text': '  ' + text + '\n', 'start': 1.0, 'end': 2.0, 'speaker': 'Speaker 1'}
    with p.native_context('plain'):
        assert ai.translate_segments([record], target, source) == [{**record, 'text': '  ' + reply + '\n'}]
        assert ai.translation_profile() == 'eurollm-plain'
    assert ai.translation_profile is original
    assert ai._translate_plain_fragment is original_fragment
    assert len(calls) == 1
    request = calls[0]
    assert 'format' not in request and request['options']['num_ctx'] == 4096
    names = {'en': 'English', 'el': 'Greek'}
    assert request['messages'] == [{'role': 'system', 'content': ''}, {'role': 'user',
        'content': f'Translate the following {names[source]} source text to {names[target]}:\n'
                   f'{names[source]}: {text}\n{names[target]}: '}]


@pytest.mark.parametrize('reply', ['Greek: Καλημέρα', '<|im_start|>assistant', ' ', 'Good morning'])
def test_plain_protocol_rejects_bad_reply_and_restores_profile(monkeypatch, controlled, reply):
    ai = p.enhancements
    monkeypatch.setattr(ai, '_ollama', lambda payload: reply)
    original = ai.translation_profile
    with pytest.raises(ai.EnhancementError):
        with p.native_context('plain'):
            ai.translate_segments([{'text': 'Good morning'}], 'el', 'en')
    assert ai.translation_profile is original


def test_plain_trial_records_protocol_and_runtime_identity(tmp_path, monkeypatch, controlled):
    monkeypatch.setattr(p, 'runtime_identity', lambda: {'profile': p.enhancements.translation_profile()})
    output, memory = tmp_path / 'translation.json', tmp_path / 'memory.json'
    assert p.run(42, output, memory, 'plain') == 0
    result = json.loads(memory.read_text())
    assert result['protocol'] == 'plain'
    assert result['model_before'] == result['model_after'] == {'profile': 'eurollm-plain'}
    assert result['source_unchanged'] and result['semantic_quality'] == 'unreviewed'
    assert p.enhancements.translation_profile() == 'json'
