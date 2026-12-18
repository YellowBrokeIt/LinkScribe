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
