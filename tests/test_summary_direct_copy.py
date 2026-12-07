"""Direct full-source copying, from actual QA 47780015649 artifact 16042769738."""
from copy import deepcopy
import json
from pathlib import Path

import enhancements as e
import pytest

CASES = json.loads((Path(__file__).parent / 'fixtures/summary_quality_cases.json').read_text(encoding='utf-8'))['cases']
SOURCE = next(c['segments'] for c in CASES if c['id'] == 'summary-en-consent-and-roles')
GREEK = next(c['segments'] for c in CASES if c['id'] == 'summary-el-workshop-counts')
# Actual English summary field was the complete 922-character transcript, exactly.
POINTS = ['Beatrice is organising a local oral-history booth',
          'Rowan lends the recorder and remains its owner',
          'Hana will operate the recorder during the event',
          'Hana is not responsible for deciding which interviews may be published',
          'There are 12 volunteer interviews on the schedule',
          'Eight speakers have agreed to an edited public quotation',
          'Four speakers have agreed only to a private recording',
          'None has given permission to publish a full recording']


@pytest.mark.parametrize('source,language,variant', [(SOURCE, 'en', 'exact'), (SOURCE, 'en', 'layout'), (GREEK, 'el', 'layout')])
def test_substantial_complete_copy_rejected(monkeypatch, source, language, variant):
    before = deepcopy(source)
    copied = ' '.join(s['text'] for s in source)
    if variant == 'layout':
        copied = copied.upper().replace('. ', '.\n\n')
    calls = []
    def respond(payload):
        calls.append(payload)
        return {'summary': copied, 'key_points': POINTS, 'chapter_title': 'Oral History Event Planning'}
    monkeypatch.setattr(e, '_ollama', respond)
    with pytest.raises(e.EnhancementError, match='entire transcript instead of a concise summary'):
        e.summarize_segments(source, language)
    assert source == before and len(calls) == 1
    assert 'not the entire transcript' in calls[0]['messages'][0]['content']


@pytest.mark.parametrize('source,language', [(SOURCE, 'en'), (GREEK, 'el')])
def test_extractive_but_condensed_summary_allowed(monkeypatch, source, language):
    condensed = source[-1]['text']
    monkeypatch.setattr(e, '_ollama', lambda payload: {'summary': condensed, 'key_points': POINTS, 'chapter_title': 'Event planning'})
    assert e.summarize_segments(source, language)['summary'] == condensed


def test_brief_exact_statement_allowed(monkeypatch):
    brief = 'The room booking is pending.'
    def respond(payload):
        assert 'not the entire transcript' not in payload['messages'][0]['content']
        return {'summary': brief, 'key_points': [brief], 'chapter_title': brief}
    monkeypatch.setattr(e, '_ollama', respond)
    assert e.summarize_segments([{'start': 0, 'text': brief}], 'en')['summary'] == brief


def test_english_substantial_direct_requests_bounded_complete_summary(monkeypatch):
    before = deepcopy(SOURCE)
    calls = []
    # Synthetic response only; deliberately includes the final decision.
    concise = ('Beatrice plans an oral-history booth, pending room confirmation. '
               'Eight of 12 volunteers permit edited quotations; four permit only private recordings. '
               'Full recordings cannot be published. The approved budget is €84.75. '
               'Beatrice must check each quotation with its speaker before publication. '
               'Hana operates and returns Rowan’s recorder; no interview has taken place.')
    def respond(payload):
        calls.append(payload)
        return {'summary': concise, 'key_points': ['Beatrice must confirm the room.', 'No interview has taken place.'],
                'chapter_title': 'Event planning'}
    monkeypatch.setattr(e, '_ollama', respond)
    assert e.summarize_segments(SOURCE, 'en')['summary'] == concise
    assert len(calls) == 1 and SOURCE == before
    request = calls[0]
    limit = len(' '.join(s['text'] for s in SOURCE).strip()) * 3 // 4
    assert request['response_schema']['properties']['summary']['maxLength'] == limit
    assert request['messages'][1]['content'] == e._summary_excerpt(e._summary_source_chunks(SOURCE, source_language='en')[0])
    system = request['messages'][0]['content']
    assert 'Read all the source before writing' in system and 'including final decisions' in system
    assert f'at most {limit} characters' in system
    assert 'permission limits' in system and 'Speaker labels' in system
    assert 'num_predict' not in request


@pytest.mark.parametrize('variant', ['oversize', 'unfinished', 'complete'])
def test_english_direct_runtime_ignoring_bound_or_hitting_cap(monkeypatch, variant):
    limit = len(' '.join(s['text'] for s in SOURCE).strip()) * 3 // 4
    answer = 'A' * (limit - 1) + ('.' if variant == 'complete' else 'x')
    if variant == 'oversize':
        answer += '.'
    monkeypatch.setattr(e, '_ollama', lambda payload: {'summary': answer, 'key_points': POINTS,
                                                      'chapter_title': 'Event planning'})
    if variant == 'complete':
        assert e.summarize_segments(SOURCE, 'en')['summary'] == answer
    else:
        with pytest.raises(e.EnhancementError, match='oversized direct summary|possibly truncated direct summary'):
            e.summarize_segments(SOURCE, 'en')


def test_greek_substantial_direct_schema_unchanged(monkeypatch):
    def respond(payload):
        assert payload['response_schema'] == e._summary_result_schema(include_chapter=True)
        assert 'Read all the source before writing' not in payload['messages'][0]['content']
        return {'summary': GREEK[-1]['text'], 'key_points': ['Ο χώρος είναι διαθέσιμος.'],
                'chapter_title': 'Εργαστήριο'}
    monkeypatch.setattr(e, '_ollama', respond)
    assert e.summarize_segments(GREEK, 'el')['summary'] == GREEK[-1]['text']
