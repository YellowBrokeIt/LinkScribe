"""Bound the actual omitted estimate without claiming model quality."""
from copy import deepcopy
import json
from pathlib import Path

import enhancements as e
import evaluate_summary_quality as qa
import pytest
from test_english_summary_count_contrast import CONSENT, ESTIMATE, MAPS, ACTUAL_FINAL, result

SENTENCE = 'A preliminary equipment estimate was €146.20, but it had not yet been accepted and no money had been paid.'


def groups(speech=SENTENCE):
    return [[{'start': 90.5, 'source_index': 1, 'speaker': 'Speaker 1', 'text': speech}],
            [{'start': 180.5, 'source_index': 2, 'text': 'Closing.'}]]


@pytest.mark.parametrize('speech', [
    SENTENCE,
    'The spending limit was €180.\n  ' + SENTENCE + ' Later they discussed receipts.',
    'The initial quote is £1,234.50, but the quote has not been approved and no money has been paid.',
    'A provisional estimate was $ 500, but it had not been accepted and no money had been paid.',
])
def test_exact_estimate_amount_and_status(speech):
    chunks = groups(speech)
    before = deepcopy(chunks)
    excerpt = e._english_unaccepted_estimate_context(chunks)
    assert excerpt.startswith('[90.5s] [speaker="Speaker 1"] ')
    text = excerpt.split('] ', 2)[-1]
    assert text in speech and text.endswith('been paid.')
    assert chunks == before
    assert e._retain_earlier_summary_excerpt(text, excerpt) == text


@pytest.mark.parametrize('speech', [
    SENTENCE.replace('not yet', 'already'),
    SENTENCE.replace('no money', 'some money'),
    SENTENCE.replace('€146.20', '€146.2'),
    SENTENCE.replace('€146.20', '€146.20.00'),
    SENTENCE.replace('€146.20', '146.20'),
    SENTENCE.rstrip('.'),
    'If ' + SENTENCE,
    'A sample notice. ' + SENTENCE,
    '“' + SENTENCE + '”',
    "'" + SENTENCE + "'",
    SENTENCE + ' ' + SENTENCE,
])
def test_unbound_or_incomplete_estimate_is_not_projected(speech):
    assert e._english_unaccepted_estimate_context(groups(speech)) == ''


@pytest.mark.parametrize('kind', ['split', 'competing', 'closing', 'competing_closing', 'byte_limit'])
def test_conservative_source_and_shared_budget(kind):
    chunks = groups()
    part = chunks[0][0]
    admitted = ''
    if kind == 'split':
        chunks[0].append({**part, 'text': 'Other fragment.'})
    elif kind == 'competing':
        chunks[0].append({**part, 'source_index': 3, 'text': SENTENCE.replace('146.20', '147.20')})
    elif kind == 'closing':
        chunks.reverse()
    elif kind == 'competing_closing':
        chunks[1].append({**part, 'source_index': 3, 'text': SENTENCE.replace('146.20', '147.20')})
    else:
        admitted = 'α' * 180
    assert e._english_unaccepted_estimate_context(chunks, admitted) == ''


def test_earlier_estimate_independent_projection(monkeypatch):
    case = next(c for c in json.loads((Path(__file__).parent / 'fixtures/summary_quality_cases.json').read_text(encoding='utf-8'))['cases'] if c['id'] == 'summary-long-en-board-game-day')
    source = deepcopy(case['segments'])
    calls = []
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', 'qwen3:4b')
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_THREADS', '4')
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_SUMMARY_MODEL', raising=False)
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_RETAIN_MODELS', raising=False)

    def transport(path, request, *, timeout):
        assert path == '/api/chat'
        control = e.is_ollama_control_request(request)
        phase = qa.summary_request_phase(request, control=control)
        if control:
            reply = {'done': True, 'done_reason': 'unload'}
        elif phase == 'map':
            note, title = MAPS[sum(event['phase'] == 'map' for event in calls)]
            reply = result(notes=note, chapter_title=title)
        else:
            assert phase == 'synthesis'
            reply = result(**ACTUAL_FINAL)
        calls.append({'kind': 'control' if control else 'inference', 'phase': phase,
                      'request': deepcopy(request), 'timeout_seconds': timeout,
                      'response_json': deepcopy(reply), 'response_evidence_available': True})
        return reply

    monkeypatch.setattr(e, 'local_ollama_json', transport)
    saved = e.summarize_segments(source, 'en')
    assert source == case['segments'] and len(calls) == 12
    assert saved['summary'].endswith(ESTIMATE + CONSENT)
    assert saved['key_points'] == ACTUAL_FINAL['key_points']
    chunks = e._summary_source_chunks(source, source_language='en')
    effective = qa.effective_summary_requests(case, calls, chunks)
    assert qa.source_requests_preserve_source(case, chunks, calls)
    assert qa.synthesis_inputs_preserved(chunks, effective)
    assert qa.english_source_excerpt_projection_preserved(case, chunks, effective, saved)
    for wrong in ('', ESTIMATE.replace('146.20', '164.20'), ESTIMATE.replace('Speaker 1', 'Speaker 2'),
                  ESTIMATE.replace('not yet', 'already'), ESTIMATE.replace('90.5s', '91.5s'),
                  ESTIMATE.replace('no money', 'money')):
        assert not qa.english_source_excerpt_projection_preserved(case, chunks, effective,
                                                                 {**saved, 'summary': saved['summary'].removesuffix(ESTIMATE + CONSENT) + wrong + CONSENT})
