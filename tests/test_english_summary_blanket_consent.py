"""Retain literal consent scope without adding inference or claiming semantic approval."""
from copy import deepcopy
import json
from pathlib import Path

import enhancements as e
import evaluate_summary_quality as qa
import pytest
from test_english_summary_count_contrast import ACTUAL_FINAL, CONSENT, ESTIMATE, MAPS, result

SENTENCE = 'No general permission to publish a full recording was agreed.'


def groups(speech=SENTENCE):
    return [[{'start': 405.5, 'source_index': 1, 'speaker': 'Speaker 2', 'text': speech}],
            [{'start': 810.5, 'source_index': 2, 'text': 'Closing.'}]]


@pytest.mark.parametrize('speech,expected', [
    (SENTENCE, SENTENCE),
    ('Earlier context.\n  ' + SENTENCE + ' Later context.', SENTENCE),
    ('No blanket consent to share the original images was granted.',
     'No blanket consent to share the original images was granted.'),
    ('No general permission to record the discussion was given.',
     'No general permission to record the discussion was given.'),
])
def test_exact_complete_scope(speech, expected):
    chunks = groups(speech)
    before = deepcopy(chunks)
    binding = '[405.5s] [speaker="Speaker 2"] ' + expected
    assert e._english_blanket_consent_context(chunks) == binding
    assert e._retain_earlier_summary_excerpt(expected, binding) == expected
    assert chunks == before


@pytest.mark.parametrize('speech', [
    SENTENCE.rstrip('.'), 'If ' + SENTENCE, '“' + SENTENCE + '”',
    "'" + SENTENCE + "'", 'A training example. ' + SENTENCE,
    SENTENCE + ' ' + SENTENCE, SENTENCE.replace('No general', 'General'),
    SENTENCE.replace('was agreed', 'may be agreed'),
])
def test_no_partial_or_hypothetical_projection(speech):
    assert e._english_blanket_consent_context(groups(speech)) == ''


@pytest.mark.parametrize('kind', ['split', 'competing', 'closing', 'competing_closing', 'duplicate_and_unique'])
def test_unique_whole_earlier_source_binding(kind):
    chunks = groups()
    part = chunks[0][0]
    another = {**part, 'source_index': 3, 'text': 'No blanket consent to share images was granted.'}
    if kind == 'split':
        chunks[0].append({**part, 'text': 'Other fragment.'})
    elif kind == 'competing':
        chunks[0].append(another)
    elif kind == 'closing':
        chunks.reverse()
    elif kind == 'competing_closing':
        chunks[1].append(another)
    else:
        part['text'] += ' ' + SENTENCE
        chunks[0].append(another)
    assert e._english_blanket_consent_context(chunks) == ''


def test_shared_utf8_budget_exact_boundary():
    chunks = groups()
    binding = '[405.5s] [speaker="Speaker 2"] ' + SENTENCE
    remainder = 420 - len(binding.encode('utf-8'))
    prior = 'α' * (remainder // 2) + 'x' * (remainder % 2)
    assert e._english_blanket_consent_context(chunks, prior) == binding
    assert e._english_blanket_consent_context(chunks, prior + 'x') == ''


@pytest.mark.parametrize('already_present', [False, True])
def test_projection_and_independent_source_check(monkeypatch, already_present):
    case = next(c for c in json.loads((Path(__file__).parent / 'fixtures/summary_quality_cases.json').read_text(encoding='utf-8'))['cases'] if c['id'] == 'summary-long-en-board-game-day')
    source = deepcopy(case['segments'])
    final = deepcopy(ACTUAL_FINAL)
    if already_present:
        final['summary'] += ' ' + SENTENCE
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
            reply = result(**final)
        calls.append({'kind': 'control' if control else 'inference', 'phase': phase,
                      'request': deepcopy(request), 'timeout_seconds': timeout,
                      'response_json': deepcopy(reply), 'response_evidence_available': True})
        return reply

    monkeypatch.setattr(e, 'local_ollama_json', transport)
    saved = e.summarize_segments(source, 'en')
    assert source == case['segments'] and len(calls) == 12
    assert saved['summary'].startswith(final['summary'])
    assert saved['summary'].endswith(ESTIMATE if already_present else ESTIMATE + CONSENT)
    assert saved['summary'].count(SENTENCE) == 1
    assert saved['key_points'] == final['key_points']
    chunks = e._summary_source_chunks(source, source_language='en')
    effective = qa.effective_summary_requests(case, calls, chunks)
    assert qa.source_requests_preserve_source(case, chunks, calls)
    assert qa.synthesis_inputs_preserved(chunks, effective)
    assert qa.english_source_excerpt_projection_preserved(case, chunks, effective, saved)
    if not already_present:
        for changed in ('', CONSENT.replace('405.5s', '406.5s'),
                        CONSENT.replace('Speaker 2', 'Speaker 3'),
                        CONSENT.replace('No general', 'General'),
                        CONSENT.replace('publish a full recording', 'publish photographs')):
            corrupted = {**saved, 'summary': saved['summary'].removesuffix(CONSENT) + changed}
            assert not qa.english_source_excerpt_projection_preserved(case, chunks, effective, corrupted)
