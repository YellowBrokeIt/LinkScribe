"""Replay the successful native map, then synthetic remaining application calls."""
from copy import deepcopy
import hashlib
import json
import pytest
import enhancements as e
import evaluate_summary_quality as qa
import probe_english_fact_full as trial
from test_english_summary_fact_recovery import ACTUAL_NOTE, ACTUAL_TITLE, REQUEST_HASH, result

ACTUAL = {'notes': [
    'Nadia proposed East Hall on 14 Sept for 36 visitors, provisional due to unconfirmed building details.',
    'Harun checks venue, Erin manages budget with receipts, Celeste reviews volunteer instructions.',
    'Team set €180 spending limit, preliminary estimate €146.20 unaccepted, no payments made.',
], 'chapter_title': 'Event Planning Details'}


def test_actual_native_map_reaches_full_synthesis(monkeypatch):
    case = next(c for c in json.loads(trial.CORPUS.read_text())['cases'] if c['id'] == trial.CASE)
    source = deepcopy(case['segments'])
    original = deepcopy(source)
    chunks = e._summary_source_chunks(source, source_language='en')
    events = []
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', 'qwen3:4b')
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_SUMMARY_MODEL', raising=False)
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_THREADS', '4')
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_RETAIN_MODELS', raising=False)

    def transport(path, request, *, timeout):
        control = e.is_ollama_control_request(request)
        phase = qa.summary_request_phase(request, control=control)
        if control:
            reply = {'done': True, 'done_reason': 'unload'}
        elif not events:
            assert hashlib.sha256(json.dumps(request, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest() == REQUEST_HASH
            reply = result(notes=ACTUAL_NOTE, chapter_title=ACTUAL_TITLE)
        elif len(events) == 1:
            assert request['messages'][0]['content'] == trial.MAP_PROMPT
            assert hashlib.sha256(request['messages'][1]['content'].encode()).hexdigest() == '21c11e3b58f0e6fa281265eea8f0e669c1e7f1c3786aa9cdc75c1bf7dc3046cc'
            reply = result(**ACTUAL)
        elif phase == 'map':
            index = len(events)
            reply = result(notes=[f'Synthetic fact {index}.'], chapter_title='Synthetic heading')
        else:
            assert phase == 'synthesis'
            assert ACTUAL['notes'][0] in request['messages'][1]['content']
            reply = result(summary='Synthetic summary.', key_points=['Synthetic point.'])
        events.append({'kind': 'control' if control else 'inference', 'phase': phase,
                       'request': deepcopy(request), 'timeout_seconds': timeout,
                       'response_json': deepcopy(reply), 'response_evidence_available': True})
        return reply

    monkeypatch.setattr(e, 'local_ollama_json', transport)
    original_schema = e._english_fact_note_schema
    with trial.candidate():
        summary = e.summarize_segments(source, 'en')
        assert source == original
        assert [x['start'] for x in summary['chapters']] == list(dict.fromkeys(g[0]['start'] for g in chunks))
        assert qa.source_requests_preserve_source(case, chunks, events)
        assert qa.synthesis_inputs_preserved(chunks, qa.effective_summary_requests(case, events, chunks))
    assert e._english_fact_note_schema is original_schema
    assert events[-1]['phase'] == 'unload'


@pytest.mark.parametrize('bad', ['word ' * 16 + 'end.', 'Two facts; joined.', 'one\ntwo.', 'x' * 137 + '.'])
def test_candidate_rejects_bad_fact_and_restores_default(bad):
    original = e._english_fact_note
    with trial.candidate():
        with pytest.raises(e.EnhancementError):
            e._english_fact_note({'notes': [bad], 'chapter_title': 'Title'}, include_chapter=True)
    assert e._english_fact_note is original


def test_reduce_preserves_existing_request_limits():
    with trial.candidate():
        assert e._english_fact_note_schema(include_chapter=False) == qa.expected_english_fact_schema('reduce')
        assert e._english_fact_note_prompt(include_chapter=False) == qa.expected_english_fact_prompt('reduce')
        assert 'later corrections supersede' in trial.REDUCE_PROMPT
        assert e._english_fact_note({'notes': ['The €146.20 estimate was not accepted.']}, include_chapter=False)['notes'] == 'The €146.20 estimate was not accepted.'
