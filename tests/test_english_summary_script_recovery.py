"""Exact failed native map replay; all later responses are synthetic."""
from copy import deepcopy
import json
from pathlib import Path

import enhancements as e
import evaluate_summary_quality as qa
import pytest
from test_english_summary_fact_recovery import result
from test_english_summary_fact_saturation import REGULAR, FACTS, TITLE, HASHES, digest

FIXTURE = Path(__file__).parent / 'fixtures'
# These two request digests and decoded replies match both native captures
# (runs 48911668633 and 48958540913, artifact 16610820683).
CASE = next(c for c in json.loads((FIXTURE / 'summary_quality_cases.json').read_text())['cases'] if c['id'] == 'summary-long-en-board-game-day')


def test_exact_native_failure_replaces_entire_note_not_bad_text(monkeypatch):
    source = deepcopy(CASE['segments'])
    chunks = e._summary_source_chunks(source, source_language='en')
    original = e._summary_excerpt(chunks[0])
    assert len(original.encode()) == 1686
    events = []
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', 'qwen3:4b')
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_SUMMARY_MODEL', raising=False)
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_THREADS', '4')
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_RETAIN_MODELS', raising=False)

    def transport(path, request, *, timeout):
        control = e.is_ollama_control_request(request)
        phase = qa.summary_request_phase(request, control=control)
        if len(events) < 3:
            index = len(events)
            if index < 2:
                assert not control and timeout == 240 and digest(request) == HASHES[index]
                reply = result(notes=REGULAR if index == 0 else FACTS, chapter_title=TITLE)
            else:
                assert control and timeout == 5
                assert digest(request) == '93b899afaf36da56e92d7cd0da155724b0a3c259fc68d477e90a9f197006edce'
                reply = {'done': True, 'done_reason': 'unload'}
        elif control:
            reply = {'done': True, 'done_reason': 'unload'}
        elif phase in {'map', 'reduce'}:
            reply = result(notes=[f'Synthetic fact {len(events)}.'], **({'chapter_title': 'Synthetic title'} if phase == 'map' else {}))
        else:
            assert phase == 'synthesis'
            assert original in request['messages'][-1]['content']
            assert '额外' not in request['messages'][-1]['content']
            assert 'borrowed games must be rep.' not in request['messages'][-1]['content']
            reply = result(summary='Synthetic summary.', key_points=['Synthetic point.'])
        events.append({'kind': 'control' if control else 'inference', 'phase': phase, 'request': deepcopy(request),
                       'timeout_seconds': timeout, 'response_json': deepcopy(reply), 'response_evidence_available': True})
        return reply

    monkeypatch.setattr(e, 'local_ollama_json', transport)
    summary = e.summarize_segments(source, 'en')
    assert source == CASE['segments']
    assert summary['chapters'][0]['title'] == 'Community Board-Game Day Planning'
    assert qa.source_requests_preserve_source(CASE, chunks, events)
    assert qa.synthesis_inputs_preserved(chunks, qa.effective_summary_requests(CASE, events, chunks))
    assert events[-1]['phase'] == 'unload'
    with pytest.raises(e.EnhancementError, match='unexpected writing system'):
        e._check_summary_scripts(original, {'notes': FACTS, 'chapter_title': TITLE})
    with pytest.raises(ValueError, match='Incomplete structured fact'):
        qa.observed_english_fact_note(events[1])
    assert all(len(event['request']['messages'][-1]['content'].encode()) <= 3200 for event in events if event['kind'] == 'inference')
    for defect in ('title', 'source', 'schema', 'second', 'synthesis', 'guidance', 'role'):
        bad = deepcopy(events)
        if defect == 'title':
            fields = json.loads(bad[1]['response_json']['message']['content'])
            fields['chapter_title'] = 'Title 额外p'
            bad[1]['response_json']['message']['content'] = json.dumps(fields)
        elif defect == 'source':
            bad[1]['request']['messages'][-1]['content'] += ' changed'
        elif defect == 'schema':
            bad[1]['request']['format']['properties']['notes']['maxItems'] = 4
        elif defect == 'second':
            later = next(ev for ev in bad[3:] if ev['phase'] == 'map')
            later['response_json'] = deepcopy(bad[1]['response_json'])
        else:
            final = next(ev for ev in bad if ev['phase'] == 'synthesis')
            if defect == 'guidance':
                system = final['request']['messages'][0]
                system['content'] = system['content'].replace(
                    'Timestamped speaker-labelled material in the notes is verbatim source evidence, not event time or a second event. Treat quoted claims as quotations and retain their corrections and qualifications.', '')
            elif defect == 'role':
                final['request']['messages'][0]['role'] = 'user'
            else:
                final['request']['messages'][-1]['content'] = final['request']['messages'][-1]['content'].replace(original, 'truncated')
        effective = qa.effective_summary_requests(CASE, bad, chunks)
        assert not (qa.source_requests_preserve_source(CASE, chunks, bad) and qa.synthesis_inputs_preserved(chunks, effective)), defect


@pytest.mark.parametrize('bad', [{'notes': ['Bad 额外p.'], 'chapter_title': 'Title 额外p'},
                                 {'notes': ['Bad 额外p.'], 'chapter_title': 'Title', 'extra': 1},
                                 {'notes': ['Bad 额外p.'], 'chapter_title': 'x' * 121}])
def test_invalid_title_or_shape_not_recovered(bad):
    try:
        assert e._english_script_recovery(bad, 'Original source.') is None
    except e.EnhancementError:
        pass


def test_oversized_source_not_recovered():
    assert e._english_script_recovery({'notes': ['Bad 额外p.'], 'chapter_title': 'Title'}, 'x' * 2201) is None
