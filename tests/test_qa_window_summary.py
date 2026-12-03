"""Offline controls for the isolated window screen, not inference evidence."""
from contextlib import nullcontext
from copy import deepcopy
import json
from pathlib import Path

import pytest
import qa_window_summary as q

CASES = [c for c in json.loads(Path('tests/fixtures/summary_quality_cases.json').read_text(encoding='utf-8'))['cases']
         if c['id'] in {'summary-long-en-board-game-day', 'summary-long-el-photo-archive'}]


@pytest.mark.parametrize('case', CASES, ids=lambda c: c['id'])
def test_exact_source_windows(case):
    before = deepcopy(case)
    windows = q.prepare(case['segments'], case['source_language'])
    assert [i for w in windows for i in w['source_indices']] == list(range(20))
    for w in windows:
        rows = []
        for i in w['source_indices']:
            segment = case['segments'][i]
            rows.append('[speaker=' + json.dumps(segment['speaker'], ensure_ascii=False) + '] ' + segment['text'])
        assert w['input'] == '\n'.join(rows)
        assert w['start'] == case['segments'][w['source_indices'][0]]['start']
        assert len(w['input'].encode()) <= q.ai.MAX_SUMMARY_INPUT_BYTES
    assert case == before


def reply(i):
    return {'summary': f'Complete factual paragraph number {i}.',
            'key_points': [f'Complete key point number {i}.'], 'chapter_title': f'Topic {i}'}


@pytest.mark.parametrize('case', CASES, ids=lambda c: c['id'])
def test_only_original_inputs_and_every_validated_window_retained(monkeypatch, case):
    calls = []
    monkeypatch.setattr(q.ai, '_ollama_phase', lambda phase: nullcontext())
    def respond(system, text, **kwargs):
        calls.append((system, text, kwargs))
        return reply(len(calls))
    monkeypatch.setattr(q.ai, '_summary_call', respond)
    state = {}
    q.screen(case, state, lambda: None)
    assert state['source_unmodified']
    assert len(calls) == len(state['windows'])
    assert [c[1] for c in calls] == [w['input'] for w in state['windows']]
    assert all(c[2]['num_predict'] == q.ai.MAX_SUMMARY_INTERMEDIATE_PREDICT for c in calls)
    assert all(c[2]['response_schema']['properties']['key_points']['maxItems'] == 1 for c in calls)
    assert state['result']['summary'].split('\n\n') == [reply(i)['summary'] for i in range(1, len(calls)+1)]
    assert ' '.join(state['result']['key_points']) == ' '.join(reply(i)['key_points'][0] for i in range(1, len(calls)+1))
    assert len(state['result']['key_points']) <= q.ai.MAX_SUMMARY_KEY_POINTS
    assert [c['start'] for c in state['result']['chapters']] == [w['start'] for w in state['windows']]


@pytest.mark.parametrize('changes', [
    {'summary': 'Unfinished factual par'}, {'key_points': ['Unfinished key poin']},
    {'key_points': []}, {'key_points': ['One.', 'Two.']}, {'summary': 'Topic 1'}, {'extra': 1},
])
def test_reject_invalid_window(changes):
    with pytest.raises((ValueError, q.ai.EnhancementError)):
        q.validate({**reply(1), **changes}, {'start': 0.5}, 'en')


def test_failed_window_does_not_publish_partial_result(monkeypatch):
    monkeypatch.setattr(q.ai, '_ollama_phase', lambda phase: nullcontext())
    responses = iter([reply(1), {**reply(2), 'summary': 'Incomplete'}])
    monkeypatch.setattr(q.ai, '_summary_call', lambda *args, **kwargs: next(responses))
    state = {}
    with pytest.raises(ValueError, match='complete sentence'):
        q.screen(CASES[0], state, lambda: None)
    assert len(state['window_results']) == 1 and 'result' not in state


def test_final_output_limits_fail_without_dropping_windows():
    results = [q.validate(reply(i), {'start': i}, 'en') for i in range(1, 12)]
    results[-1]['key_points'][0] = 'a' * 900
    with pytest.raises(q.ai.EnhancementError):
        q.assemble(results)
    results[-1]['key_points'][0] = 'Valid point.'
    results[-1]['chapters'][0]['start'] = 1
    with pytest.raises(ValueError, match='chapter'):
        q.assemble(results)
