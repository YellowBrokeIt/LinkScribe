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


@pytest.mark.parametrize('summary', [TITLE + '.', TITLE.upper() + '!', '  ' + TITLE.replace(' ', '  ') + ' . '])
def test_substantial_direct_source_rejects_repeated_title(monkeypatch, summary):
    source = deepcopy(SOURCE)
    calls = []
    def respond(payload):
        calls.append(payload)
        return {'sentences': [summary], 'key_points': [1], 'chapter_title': TITLE}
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
        return {'sentences': [summary], 'key_points': [1], 'chapter_title': TITLE}
    monkeypatch.setattr(e, '_ollama', respond)
    assert e.summarize_segments(deepcopy(SOURCE), 'el')['summary'] == summary
    assert len(calls) == 1
    assert 'διαφορετικές πλήρεις προτάσεις' in calls[0]['messages'][0]['content']
    assert 'chapter_title: σύντομος ελληνικός τίτλος, όχι στην περίληψη.' in calls[0]['messages'][0]['content']


@pytest.mark.parametrize('compact_quote', [False, True])
def test_both_quote_prompt_variants_exclude_heading_from_summary(compact_quote):
    prompt = e._greek_direct_indexed_prompt(5, 600, 700, has_speakers=False,
                                           word_target=90, quoted_speech=True,
                                           compact_quote=compact_quote)
    assert 'διαφορετικές πλήρεις προτάσεις' in prompt
    expected = ('chapter_title: σύντομος ελληνικός τίτλος, όχι στην περίληψη.'
                if compact_quote else
                'Στο chapter_title σύντομος ελληνικός τίτλος, όχι μέσα στην περίληψη.')
    assert expected in prompt


def test_short_statement_may_serve_as_both_fields(monkeypatch):
    text = 'Meeting postponed.'
    monkeypatch.setattr(e, '_ollama', lambda payload: {'summary': text, 'key_points': [text], 'chapter_title': text})
    assert e.summarize_segments([{'start': 0, 'text': text}], 'en')['summary'] == text


def test_substantial_direct_source_without_generated_title_keeps_fallback(monkeypatch):
    monkeypatch.setattr(e, '_ollama', lambda payload: {'sentences': ['Δύο συναντήσεις επιβεβαιώθηκαν.'], 'key_points': [1]})
    result = e.summarize_segments(deepcopy(SOURCE), 'el')
    assert result['chapters'][0]['title'] == 'Ενότητα απομαγνητοφώνησης'


def test_substantial_single_segment_also_rejects_heading_only(monkeypatch):
    text = 'The room is available. The final booking still needs written approval. ' * 6
    monkeypatch.setattr(e, '_ollama', lambda payload: {'summary': 'Meeting schedule', 'key_points': ['Approval pending.'], 'chapter_title': 'Meeting schedule'})
    with pytest.raises(e.EnhancementError, match='chapter title instead of a factual summary'):
        e.summarize_segments([{'start': 0, 'text': text}], 'en')
