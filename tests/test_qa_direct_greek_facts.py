"""Transport and validation probes; synthetic replies, not model evidence."""
from copy import deepcopy
import json
from pathlib import Path
import pytest
import enhancements as e
from qa_direct_greek_facts import candidate
from test_greek_summary_length_recovery import run_summary, result, length_failure
import evaluate_summary_quality as evaluator


@pytest.mark.parametrize('case_id', ['summary-el-workshop-counts', 'summary-el-quotation-and-correction'])
def test_exact_source_direct_contract(monkeypatch, case_id):
    corpus = json.loads((Path(__file__).parent / 'fixtures/summary_quality_cases.json').read_text())
    case = next(c for c in corpus['cases'] if c['id'] == case_id)
    source = deepcopy(case['segments'])
    before = deepcopy(source)
    baseline, compact = [], []
    points = ['Η πρώτη απόφαση εκκρεμεί. Η διόρθωση διατηρείται.', 'Η δεύτερη επιβεβαιώθηκε.']
    title = 'Αποφάσεις'
    old = run_summary(monkeypatch, 'el', source, lambda *_: result(summary=' '.join(points), key_points=points, chapter_title=title), baseline)
    with candidate():
        new = run_summary(monkeypatch, 'el', source, lambda *_: result(key_points=points, chapter_title=title), compact)
    assert new == old and source == before
    assert [r['phase'] for r in compact] == ['direct', 'unload']
    a, b = baseline[0]['request'], compact[0]['request']
    assert {k:v for k,v in a.items() if k not in ('messages', 'format')} == {k:v for k,v in b.items() if k not in ('messages', 'format')}
    assert a['messages'][1] == b['messages'][1]
    assert compact[0]['timeout_seconds'] == baseline[0]['timeout_seconds'] == 240
    assert set(b['format']['properties']) == {'key_points', 'chapter_title'}
    assert b['format']['properties']['key_points'] == a['format']['properties']['key_points']
    assert 'instead of dropping later facts' in b['messages'][0]['content']
    assert evaluator.source_requests_preserve_source(case, e._summary_source_chunks(source, source_language='el'), compact)
    assert evaluator.synthesis_inputs_preserved(e._summary_source_chunks(source, source_language='el'), compact[:1])
    assert compact[-1] == baseline[-1]


@pytest.mark.parametrize('fields', [
    {'key_points': ['Ατελής πρόταση'], 'chapter_title': 'Τίτλος'},
    {'key_points': ['Ίδιο.', 'Ίδιο.'], 'chapter_title': 'Τίτλος'},
    {'key_points': [], 'chapter_title': 'Τίτλος'},
    {'key_points': ['Απόφαση.'], 'chapter_title': ''},
    {'key_points': ['Απόφαση.'], 'chapter_title': 'Τίτλος', 'summary': 'Πρόσθετο.'},
    {'key_points': ['α' * 900 + '.'], 'chapter_title': 'Τίτλος'},
    {'key_points': [1], 'chapter_title': 'Τίτλος'},
    {'key_points': ['...'], 'chapter_title': 'Τίτλος'},
])
def test_rejects_bad_groups(monkeypatch, fields):
    with candidate(), pytest.raises(e.EnhancementError):
        run_summary(monkeypatch, 'el', [{'start': 0, 'text': 'Πραγματικό κείμενο.'}], lambda *_: result(**fields), [])


def test_length_failure_not_recovered_or_saved(monkeypatch):
    with candidate(), pytest.raises(e.EnhancementError):
        run_summary(monkeypatch, 'el', [{'start': 0, 'text': 'Πραγματικό κείμενο.'}], lambda *_: length_failure(), [])


def test_non_greek_direct_unchanged(monkeypatch):
    original = e._summary_call
    source = [{'start': 0, 'text': 'The event was postponed.'}]
    calls = []
    with candidate():
        run_summary(monkeypatch, 'en', source, lambda *_: result(summary='The event was postponed.', key_points=['It was postponed.'], chapter_title='Event'), calls)
    assert 'summary' in calls[0]['request']['format']['properties']
    assert e._summary_call is original
