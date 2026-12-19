"""Bound the amount of English source competing for a single map-note budget.

The retained actual failing input and output are evidence; synthetic replies
below exercise the changed request geometry, not model accuracy.
"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

import enhancements as e
import evaluate_summary_quality as qa
import pytest

CASES = json.loads((Path(__file__).parent / 'fixtures/summary_quality_cases.json').read_text(encoding='utf-8'))['cases']


def test_actual_failed_english_map_is_split_at_source_boundaries(monkeypatch):
    case = next(c for c in CASES if c['id'] == 'summary-long-en-board-game-day')
    source = deepcopy(case['segments'])
    original = deepcopy(source)
    baseline = e._summary_source_chunks(source)
    old_request = e._summary_excerpt(baseline[0])
    assert len(old_request.encode()) == 2954
    assert hashlib.sha256(old_request.encode()).hexdigest() == '59c1653d70db1ed2c6c009bc71fecce1c7bc25d865622528eb3bebdbfe65a209'
    actual_note = ('Nadia opened the planning meeting for a community board-game day intended for neighbours '
                   'wanting to try unfamiliar games with patient volunteer help. The event was proposed to use '
                   'East Hall on 14 September with 36 visitors, but the building manager had not confirmed '
                   'the room or date, making all details provisional. Harun was responsible for checking '
                   'venue and access arrangements, Erin managed the budget and kept rece')
    assert len(actual_note) == 420
    with pytest.raises(e.EnhancementError, match='possibly truncated'):
        e._summary_note({'notes': actual_note}, e.MAX_SUMMARY_NOTE_BYTES)
    candidate = e._summary_source_chunks(source, source_language='en')
    assert len(candidate) == 6
    assert [part for g in candidate for part in g] == [part for g in baseline for part in g]
    assert candidate[0] + candidate[1] == baseline[0]
    assert max(len(e._summary_excerpt(g).encode()) for g in candidate) <= 1900
    assert candidate[-1] == baseline[-1]
    assert qa.source_coverage(case, candidate)
    calls = []
    def respond(payload):
        calls.append(deepcopy(payload))
        if 'notes' in payload['response_schema']['properties']:
            return {'notes': f'Synthetic note {len(calls)}.', 'chapter_title': 'Synthetic title'}
        return {'summary': 'Synthetic summary.', 'key_points': ['Synthetic protocol check.']}
    monkeypatch.setattr(e, '_ollama', respond)
    result = e.summarize_segments(source, 'en')
    assert [p['messages'][-1]['content'] for p in calls[:-1]] == [e._summary_excerpt(g) for g in candidate]
    assert [c['start'] for c in result['chapters']] == [g[0]['start'] for g in candidate]
    assert source == original


def test_no_extra_maps_for_short_or_indivisible_source():
    for source in ([{'start': 0, 'text': 'A' * 2900}],
                   [{'start': 0, 'text': 'A' * 2900}, {'start': 1, 'text': 'B' * 2900}],
                   [{'start': 0, 'text': 'A' * 4900}]):
        assert e._summary_source_chunks(source, source_language='en') == e._summary_source_chunks(source)


def test_no_new_empty_group_or_split_segment():
    source = [{'start': 0, 'text': 'A' * 2500}, {'start': 1, 'text': ' ' * 600},
              {'start': 2, 'text': 'B' * 2000}]
    assert e._summary_source_chunks(source, source_language='en') == e._summary_source_chunks(source)
