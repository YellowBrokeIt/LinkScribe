"""Direct-summary field separation; retained model replay, not an inference test."""
from copy import deepcopy
import json
from pathlib import Path

import enhancements as e
import pytest


CASES = json.loads((Path(__file__).parent / 'fixtures/summary_quality_cases.json').read_text(encoding='utf-8'))['cases']
SOURCE = next(c['segments'] for c in CASES if c['id'] == 'summary-el-quotation-and-correction')
TITLE = 'Σύνοψη του προγράμματος συναντήσεων'
POINTS = ['Η πρώτη επιβεβαιωμένη συνάντηση θα γίνει στην αίθουσα Β',
          'Η τρίτη συνάντηση θα προστεθεί μετά την απάντηση του εισηγητή']


@pytest.mark.parametrize('summary', [TITLE, TITLE.upper() + '!', '  ' + TITLE.replace(' ', '  ') + ' . '])
def test_substantial_direct_source_rejects_repeated_title(monkeypatch, summary):
    source = deepcopy(SOURCE)
    calls = []
    def respond(payload):
        calls.append(payload)
        return {'summary': summary, 'key_points': POINTS, 'chapter_title': TITLE}
    monkeypatch.setattr(e, '_ollama', respond)
    with pytest.raises(e.EnhancementError, match='chapter title instead of a factual summary'):
        e.summarize_segments(source, 'el')
    assert source == SOURCE and len(calls) == 1
    assert calls[0]['messages'][1]['content'] == e._summary_excerpt(e._summary_source_chunks(source)[0])


def test_direct_prompt_distinguishes_heading_and_facts(monkeypatch):
    calls = []
    summary = TITLE + ': Δύο συναντήσεις επιβεβαιώθηκαν, η τρίτη εκκρεμεί.'
    def respond(payload):
        calls.append(payload)
        return {'summary': summary, 'key_points': POINTS, 'chapter_title': TITLE}
    monkeypatch.setattr(e, '_ollama', respond)
    assert e.summarize_segments(deepcopy(SOURCE), 'el')['summary'] == summary
    assert len(calls) == 1
    assert 'Η σύνοψη να δηλώνει γεγονότα και όχι απλώς το θέμα' in calls[0]['messages'][0]['content']
    assert 'μην αντιγράφεις τον τίτλο στο summary' in calls[0]['messages'][0]['content']


def test_short_statement_may_serve_as_both_fields(monkeypatch):
    text = 'Meeting postponed.'
    monkeypatch.setattr(e, '_ollama', lambda payload: {'summary': text, 'key_points': [text], 'chapter_title': text})
    assert e.summarize_segments([{'start': 0, 'text': text}], 'en')['summary'] == text


def test_substantial_direct_source_without_generated_title_keeps_fallback(monkeypatch):
    monkeypatch.setattr(e, '_ollama', lambda payload: {'summary': 'Two meetings were confirmed.', 'key_points': POINTS})
    result = e.summarize_segments(deepcopy(SOURCE), 'el')
    assert result['chapters'][0]['title'] == 'Ενότητα απομαγνητοφώνησης'


def test_substantial_single_segment_also_rejects_heading_only(monkeypatch):
    text = 'The room is available. The final booking still needs written approval. ' * 6
    monkeypatch.setattr(e, '_ollama', lambda payload: {'summary': 'Meeting schedule', 'key_points': ['Approval pending.'], 'chapter_title': 'Meeting schedule'})
    with pytest.raises(e.EnhancementError, match='chapter title instead of a factual summary'):
        e.summarize_segments([{'start': 0, 'text': text}], 'en')
