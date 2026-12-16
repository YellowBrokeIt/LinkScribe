"""Local contracts for the focused native trial (no model inference here)."""
from copy import deepcopy
import json
from types import SimpleNamespace

import pytest
import probe_marian_failed_cases as p


def test_frozen_exposed_selection_and_source():
    assert p.verify_source() == p.SOURCE_HASHES
    cases = p.evaluator.select_cases(p.evaluator.read_corpus(p.evaluator.DEFAULT_CORPUS), p.CASE_IDS)
    assert [case['id'] for case in cases] == list(p.CASE_IDS)
    assert all(case['source_language'] == 'en' and case['target_language'] == 'el' for case in cases)


def fake_runtime(monkeypatch, mismatch=None):
    monkeypatch.setenv('LINKSCRIBE_TRANSLATION_BACKEND', 'marian')
    monkeypatch.setenv('LINKSCRIBE_TRANSLATION_THREADS', '4')
    monkeypatch.setattr(p.importlib.metadata, 'version', lambda name: p.VERSIONS[name])
    manifest = {'files': {'model.bin': {'sha256': p.MODEL_SHA}}, 'converter_version': p.VERSIONS['ctranslate2']}
    if mismatch == 'hash':
        manifest['files']['model.bin']['sha256'] = '0' * 64
    if mismatch == 'converter':
        manifest['converter_version'] = 'wrong'
    calls = []
    monkeypatch.setattr(p.mt, '_read_manifest', lambda directory, pair, verify_files:
                        calls.append((pair, verify_files)) or manifest)
    return calls


@pytest.mark.parametrize('mismatch', ['hash', 'converter', 'threads', 'backend', 'version'])
def test_runtime_mismatch_is_rejected_before_inference(monkeypatch, mismatch):
    fake_runtime(monkeypatch, mismatch)
    if mismatch == 'threads':
        monkeypatch.setenv('LINKSCRIBE_TRANSLATION_THREADS', '8')
    if mismatch == 'backend':
        monkeypatch.setenv('LINKSCRIBE_TRANSLATION_BACKEND', 'ollama')
    if mismatch == 'version':
        monkeypatch.setattr(p.importlib.metadata, 'version', lambda name: 'wrong')
    with pytest.raises(ValueError):
        p.verify_runtime()


def test_runtime_verifies_exact_cached_bytes_without_setup(monkeypatch):
    calls = fake_runtime(monkeypatch)
    assert p.verify_runtime()['model_sha256'] == p.MODEL_SHA
    assert calls == [('en-el', True)]


@pytest.mark.parametrize('failure', [None, 'evaluator', 'memory', 'identity', 'source'])
def test_measured_trial_preserves_failure_and_scope(monkeypatch, tmp_path, failure):
    fake_runtime(monkeypatch)
    if failure == 'source':
        values = iter([p.SOURCE_HASHES, {'changed': 'hash'}])
        monkeypatch.setattr(p, 'verify_source', lambda: next(values))
    model = {'model_sha256': p.MODEL_SHA, 'archive_sha256': p.mt.MODEL_SPECS[p.PAIR]['archive_sha256'],
             'settings': {'intra_threads': 4}, **p.VERSIONS}
    if failure == 'identity':
        model['model_sha256'] = 'wrong'
    original = {'complete': True, 'corpus_complete': False, 'semantic_quality': 'unreviewed',
                'runtime': {'models': {p.PAIR: model}}, 'cases': [{'id': c} for c in p.CASE_IDS]}
    def evaluate(corpus, output, case_ids, fail_on_review):
        assert corpus == p.evaluator.DEFAULT_CORPUS and case_ids == p.CASE_IDS and fail_on_review
        return deepcopy(original), int(failure == 'evaluator')
    monkeypatch.setattr(p.evaluator, 'evaluate', evaluate)
    monkeypatch.setattr(p.resource, 'getrusage', lambda *_: SimpleNamespace(
        ru_maxrss=(6145 if failure == 'memory' else 519) * 1024))
    output = tmp_path / 'result.json'
    assert p.evaluate(output) == int(failure is not None)
    report = json.loads(output.read_text())
    assert all(report[k] == v for k, v in original.items())
    evidence = report['focused_trial']
    assert evidence['semantic_quality'] == 'unreviewed' and not evidence['whole_machine_fit_approved']
    assert evidence['process_memory_budget_passed'] is (failure != 'memory')
    assert evidence['runtime_matches'] is (failure != 'identity')
    assert evidence['source_unchanged'] is (failure != 'source')
