"""One exact original English map may replace a capped generated note.

Actual failed first map is retained; subsequent replies are synthetic.
"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

import enhancements as e
import pytest
from test_greek_summary_length_recovery import evaluator, result, run_summary

OBSERVED = ('Nadia opened the community board-game day planning meeting for neighbours seeking unfamiliar '
            'games with volunteer help. The event was proposed for East Hall on 14 September with 36 '
            'visitors, but the building manager had not confirmed the room or date. Harun checked venue '
            'and access; Erin managed budget and receipts; Celeste reviewed volunteer instructions. None '
            'of the assignments transferred ownership of borrowed box')
TITLE = 'Community Board-Game Day Planning'


def test_actual_capped_map_replaced_by_exact_original(monkeypatch):
    corpus = json.loads((Path(__file__).parent / 'fixtures/summary_quality_cases.json').read_text(encoding='utf-8'))
    case = next(c for c in corpus['cases'] if c['id'] == 'summary-long-en-board-game-day')
    source = deepcopy(case['segments'])
    chunks = e._summary_source_chunks(source, source_language='en')
    first = e._summary_excerpt(chunks[0])
    assert len(OBSERVED) == 420 and len(first.encode()) == 1686
    assert hashlib.sha256(first.encode()).hexdigest() == '21c11e3b58f0e6fa281265eea8f0e669c1e7f1c3786aa9cdc75c1bf7dc3046cc'
    events = []

    def respond(phase, request):
        user = request['messages'][-1]['content']
        if phase == 'map':
            if user == first:
                return result(notes=OBSERVED, chapter_title=TITLE)
            return result(notes='Synthetic note. ' + 'x' * 330 + '.', chapter_title='Other topic')
        assert OBSERVED not in user
        if phase == 'reduce':
            assert first not in user
            return result(notes='Synthetic compressed notes.')
        assert first in user
        assert 'Recording offsets in brackets are not event dates or times' in request['messages'][0]['content']
        return result(summary='Synthetic summary.', key_points=['Synthetic point.'])

    output = run_summary(monkeypatch, 'en', source, respond, events)
    assert source == case['segments']
    assert output['chapters'][0]['title'] == TITLE
    calls = [event for event in events if event['kind'] == 'inference']
    assert len([event for event in calls if event['phase'] == 'map']) == len(chunks)
    assert any(event['phase'] == 'reduce' for event in calls)
    assert all(len(event['request']['messages'][-1]['content'].encode()) <= 3200 for event in calls)
    assert evaluator.source_requests_preserve_source(case, chunks, events)
    effective = evaluator.effective_summary_requests(case, events, chunks)
    assert evaluator.synthesis_inputs_preserved(chunks, effective, source_language='en')
    assert not evaluator.synthesis_inputs_preserved(chunks, effective, source_language='el')
    for wrong in (OBSERVED, first[:-1], first.replace('Speaker 2', 'Speaker 1'), ''):
        changed = deepcopy(effective)
        changed[-1]['request']['messages'][-1]['content'] = changed[-1]['request']['messages'][-1]['content'].replace(first, wrong)
        assert not evaluator.synthesis_inputs_preserved(chunks, changed, source_language='en')


@pytest.mark.parametrize('language,texts,failed_map', [
    ('en', ['A' * 1700] * 4, 2),  # only one capped map may recover
    ('en', ['A' * 2000] * 2, 1),  # original exceeds separate source bound
    ('en', ['A' * 4500], 2),      # partial source segment cannot recover
    ('el', ['α' * 900] * 2, 1),   # Greek policy unchanged
])
def test_uneligible_capped_map_fails_closed(monkeypatch, language, texts, failed_map):
    source = [{'start': i * 10, 'text': text} for i, text in enumerate(texts)]
    events = []
    count = 0
    def respond(phase, request):
        nonlocal count
        assert phase == 'map'
        count += 1
        return result(notes=OBSERVED if (count >= failed_map or failed_map == 2 and len(texts) == 4) else 'Complete fact.', chapter_title=TITLE)
    with pytest.raises(e.EnhancementError, match='possibly truncated summary notes'):
        run_summary(monkeypatch, language, source, respond, events)
    assert count == failed_map
