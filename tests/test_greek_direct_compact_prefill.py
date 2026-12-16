"""Synthetic request tests for the isolated compact direct prompt trial."""
from copy import deepcopy
import json

import enhancements as e
import evaluate_summary_quality as qa
import probe_greek_direct_compact_prefill as p
import pytest
from test_greek_summary_length_recovery import result, run_summary


@pytest.mark.parametrize('case_id', p.CASES)
def test_only_system_message_changes(monkeypatch, case_id):
    _, cases, _ = qa.read_corpus(p.CORPUS, [case_id])
    source = cases[0]['segments']
    before = deepcopy(source)
    parent, candidate = [], []

    def reply(phase, request):
        assert phase == 'direct'
        return result(sentences=['Υπάρχουν συγκεκριμένες αποφάσεις.'],
                      key_points=[1], chapter_title='Αποφάσεις')

    baseline = run_summary(monkeypatch, 'el', source, reply, parent)
    monkeypatch.setattr(e, '_greek_direct_indexed_prompt', p.compact_prompt)
    changed = run_summary(monkeypatch, 'el', source, reply, candidate)
    assert source == before and changed == baseline
    assert [event['phase'] for event in candidate] == ['direct', 'unload']
    assert candidate[1] == parent[1]
    old = parent[0]['request']['messages'][0]['content']
    new = candidate[0]['request']['messages'][0]['content']
    assert len(new.encode()) < len(old.encode()) * 0.75
    restored = deepcopy(candidate[0])
    restored['request']['messages'][0]['content'] = old
    assert restored == parent[0]
    assert qa.source_requests_preserve_source(cases[0], e._summary_source_chunks(source, source_language='el'), candidate)


@pytest.mark.parametrize('speakers', [False, True])
@pytest.mark.parametrize('conditional', [False, True])
def test_prompt_keeps_semantic_and_budget_instructions(speakers, conditional):
    prompt = p.compact_prompt(7, 515, 644, has_speakers=speakers,
                              word_target=77, conditional_postponement=conditional)
    for phrase in ('Greek output only', '77 words', '515 characters', '644 joined characters',
                   '7 short complete distinct sentences', 'final decisions, corrections, conditions and pending actions',
                   'actors, quantities, units, negation, permission limits', 'record, publish, use, disclose',
                   'completed acts, plans and unresolved questions', 'quoted examples or instructions as facts',
                   'distinct 1-based sentence indices', 'No copying, filler, truncation'):
        assert phrase in prompt
    assert ('speaker labels are annotations' in prompt) is speakers
    assert ('conditional postponement in the future tense' in prompt) is conditional


def test_trial_refuses_wrong_runtime(monkeypatch, tmp_path):
    monkeypatch.setattr(qa, 'runtime_identity', lambda _: {'configured_model': 'wrong'})
    with pytest.raises(ValueError, match='exact parent runtime'):
        p.main(tmp_path / 'report.json')


def test_trial_restores_original_prompt_after_failure(monkeypatch, tmp_path):
    original = e._greek_direct_indexed_prompt
    identity = {'configured_model': 'qwen3:4b', 'model': {'digest': p.MODEL_DIGEST},
                'version': {'version': '0.40.12'},
                'inference_options': {'temperature': 0, 'num_ctx': 8192,
                                      'num_predict': 2048, 'num_thread': 4}}
    monkeypatch.setattr(qa, 'runtime_identity', lambda _: identity)

    def fail(args):
        assert e._greek_direct_indexed_prompt is p.compact_prompt
        raise RuntimeError('trial failure')

    monkeypatch.setattr(qa, 'main', fail)
    with pytest.raises(RuntimeError, match='trial failure'):
        p.main(tmp_path / 'report.json')
    assert e._greek_direct_indexed_prompt is original


def test_trial_retains_evidence_and_selected_scope(monkeypatch, tmp_path):
    original = e._greek_direct_indexed_prompt
    identity = {'configured_model': 'qwen3:4b', 'model': {'digest': p.MODEL_DIGEST},
                'version': {'version': '0.40.12'},
                'inference_options': {'temperature': 0, 'num_ctx': 8192,
                                      'num_predict': 2048, 'num_thread': 4}}
    monkeypatch.setattr(qa, 'runtime_identity', lambda _: identity)
    path = tmp_path / 'report.json'

    def evaluate(args):
        assert args == ['--corpus', str(p.CORPUS), '--output', str(path),
                        '--case', p.CASES[0], '--case', p.CASES[1]]
        assert e._greek_direct_indexed_prompt is p.compact_prompt
        qa.checkpoint(path, {'runtime_before': identity, 'selected_case_ids': list(p.CASES),
                             'semantic_quality': 'unreviewed', 'complete': True})
        return 1

    monkeypatch.setattr(qa, 'main', evaluate)
    assert p.main(path) == 1
    report = json.loads(path.read_text())
    trial = report['isolated_prompt_trial']
    assert trial['source_unchanged'] and trial['production_prompt_restored']
    assert trial['development_only'] and trial['semantic_quality'] == 'unreviewed'
    assert e._greek_direct_indexed_prompt is original
