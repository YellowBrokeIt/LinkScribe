"""Actual capped English response; subsequent model replies are synthetic."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

import enhancements as e
import evaluate_summary_quality as qa
import pytest

ACTUAL_NOTE = (
    'Nadia opened the community board-game day planning meeting for neighbours seeking unfamiliar '
    'games with volunteer help. The event was proposed for East Hall on 14 September with 36 '
    'visitors, but the building manager had not confirmed the room or date. Harun checked venue '
    'and access, Erin managed budget and receipts, Celeste reviewed volunteer instructions, '
    'and Nadia coordinated public announcement. None of the tasks,'
)
ACTUAL_TITLE = 'Community Board-Game Day Planning'
REQUEST_HASH = '0df696d1eb26911fe82c7efb924cede7b74f653e756ac8139a184e2698590e36'


def result(**fields):
    return {'done': True, 'done_reason': 'stop', 'message': {'content': json.dumps(fields)}}


def test_actual_cap_recovery_retains_source_and_replays_synthesis(monkeypatch):
    cases = json.loads((Path(__file__).parent / 'fixtures/summary_quality_cases.json').read_text(encoding='utf-8'))['cases']
    case = next(c for c in cases if c['id'] == 'summary-long-en-board-game-day')
    source = deepcopy(case['segments'])
    original = deepcopy(source)
    chunks = e._summary_source_chunks(source, source_language='en')
    events = []
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', 'qwen3:4b')
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_SUMMARY_MODEL', raising=False)
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_THREADS', '4')
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_RETAIN_MODELS', raising=False)

    def transport(path, request, *, timeout):
        assert path == '/api/chat'
        control = e.is_ollama_control_request(request)
        phase = qa.summary_request_phase(request, control=control)
        if control:
            reply = {'done': True, 'done_reason': 'unload'}
        elif not events:
            assert hashlib.sha256(json.dumps(request, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest() == REQUEST_HASH
            assert len(ACTUAL_NOTE) == 420
            reply = result(notes=ACTUAL_NOTE, chapter_title=ACTUAL_TITLE)
        elif phase == 'map':
            index = len([event for event in events if event['phase'] == 'map'])
            assert request['format']['properties']['notes']['type'] == 'array'
            assert request['options']['num_predict'] == 384
            reply = result(notes=[f'Synthetic fact {index}.', f'Second fact {index}.'], chapter_title='Synthetic heading')
        else:
            assert phase == 'synthesis'
            assert ACTUAL_NOTE not in request['messages'][-1]['content']
            reply = result(summary='Synthetic summary.', key_points=['Synthetic point.'])
        events.append({'kind': 'control' if control else 'inference', 'phase': phase,
                       'request': deepcopy(request), 'timeout_seconds': timeout,
                       'response_json': deepcopy(reply), 'response_evidence_available': True})
        return reply

    monkeypatch.setattr(e, 'local_ollama_json', transport)
    summary = e.summarize_segments(source, 'en')
    assert source == original
    assert [item['start'] for item in summary['chapters']] == list(dict.fromkeys(group[0]['start'] for group in chunks))
    calls = [event for event in events if event['kind'] == 'inference']
    assert len(calls) == len(chunks) + 2
    assert calls[0]['request']['messages'][1] == calls[1]['request']['messages'][1]
    assert events[-1]['phase'] == 'unload'
    effective = qa.effective_summary_requests(case, events, chunks)
    assert qa.source_requests_preserve_source(case, chunks, events)
    assert qa.synthesis_inputs_preserved(chunks, effective)
    for defect in ('model', 'source', 'prompt', 'budget', 'repeat', 'partial', 'duplicate', 'wrong_language', 'synthesis'):
        bad = deepcopy(events)
        inference = [event for event in bad if event['kind'] == 'inference']
        if defect == 'model':
            inference[1]['request']['model'] = 'another-model'
        elif defect == 'source':
            inference[1]['request']['messages'][1]['content'] += ' changed'
        elif defect == 'prompt':
            inference[1]['request']['messages'][0]['content'] += ' changed'
        elif defect == 'budget':
            inference[1]['request']['options']['num_predict'] += 1
        elif defect == 'repeat':
            inference[2]['request'] = deepcopy(inference[0]['request'])
            inference[2]['response_json'] = deepcopy(inference[0]['response_json'])
        elif defect == 'partial':
            inference[2]['response_json'] = result(notes=['Unfinished and'], chapter_title='Heading')
        elif defect == 'duplicate':
            inference[2]['response_json'] = result(notes=['Same fact.', 'Same fact!'], chapter_title='Heading')
        elif defect == 'synthesis':
            inference[-1]['request']['messages'][1]['content'] += ' changed'
        check_case = {**case, 'source_language': 'el'} if defect == 'wrong_language' else case
        assert not (qa.source_requests_preserve_source(check_case, chunks, bad)
                    and qa.synthesis_inputs_preserved(chunks, qa.effective_summary_requests(check_case, bad, chunks))), defect


@pytest.mark.parametrize('notes', [[], ['One.'] * 4, ['Incomplete'], ['x' * 138 + '.'],
                                  ['Same fact.', 'same FACT!'], ['.'], ['Invalid\ud800.'], 'Not an array.'])
def test_structured_notes_reject_invalid_values(notes):
    with pytest.raises(e.EnhancementError):
        e._english_fact_note({'notes': notes, 'chapter_title': 'Title'}, include_chapter=True)


def test_structured_note_total_stays_below_existing_cap():
    notes = [prefix + 'x' * 136 + '.' for prefix in 'ABC']
    assert len(e._english_fact_note({'notes': notes}, include_chapter=False)['notes']) == 416
