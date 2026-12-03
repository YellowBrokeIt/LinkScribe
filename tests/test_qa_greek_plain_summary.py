"""Synthetic transport controls, not evidence of actual Greek model quality."""
from copy import deepcopy
import json
from pathlib import Path
import pytest
import enhancements as e
import evaluate_summary_quality as evaluator
from qa_greek_plain_summary import candidate, parse_response, plain_direct_request
from test_greek_summary_length_recovery import run_summary, result

TITLE = 'Αποφάσεις εργαστηρίου'
POINTS = ['Η πρώτη απόφαση παραμένει ακόμη εκκρεμής.', 'Η δεύτερη απόφαση επιβεβαιώθηκε σήμερα.']
RAW = 'Τίτλος: ' + TITLE + '\n' + '\n'.join('- ' + x for x in POINTS)


@pytest.mark.parametrize('case_id', ['summary-el-workshop-counts', 'summary-el-quotation-and-correction'])
def test_exact_source_and_transport(monkeypatch, case_id):
    corpus = json.loads((Path(__file__).parent / 'fixtures/summary_quality_cases.json').read_text())
    case = next(c for c in corpus['cases'] if c['id'] == case_id)
    source = deepcopy(case['segments'])
    before = deepcopy(source)
    baseline, events = [], []
    old = run_summary(monkeypatch, 'el', source, lambda *_: result(**parse_response(RAW)), baseline)
    with candidate():
        new = run_summary(monkeypatch, 'el', source, lambda *_: {'done': True, 'done_reason': 'stop', 'message': {'content': RAW}}, events)
    assert new == old and source == before
    assert [r['phase'] for r in events] == ['direct', 'unload']
    a, b = baseline[0]['request'], events[0]['request']
    assert {k:v for k,v in a.items() if k not in ('messages', 'format')} == {k:v for k,v in b.items() if k not in ('messages', 'format')}
    assert plain_direct_request(b) and a['messages'][1] == b['messages'][1]
    assert events[0]['timeout_seconds'] == baseline[0]['timeout_seconds'] == 240
    chunks = e._summary_source_chunks(source, source_language='el')
    assert evaluator.source_requests_preserve_source(case, chunks, events)
    assert evaluator.synthesis_inputs_preserved(chunks, evaluator.effective_summary_requests(case, events, chunks))


@pytest.mark.parametrize('raw', [None, '', RAW.replace('Τίτλος:', 'Title:'), RAW.splitlines()[0],
    RAW.replace('- ', '', 1), RAW + '\nextra', RAW + '\n- Μια άλλη ελλιπής πρόταση',
    RAW.replace(POINTS[0], 'Μόνο τίτλος.'), RAW.replace(POINTS[1], POINTS[0]),
    RAW.replace(TITLE, 'English title'), RAW.replace(POINTS[0], 'Only English words here.'),
    RAW + '\n' + '\n'.join('- ' + POINTS[0] for _ in range(7))])
def test_rejects_bad_response(raw):
    with pytest.raises(e.EnhancementError):
        parse_response(raw)


def test_length_failure_not_saved(monkeypatch):
    events = []
    with candidate(), pytest.raises(e.EnhancementError, match='response limit'):
        run_summary(monkeypatch, 'el', [{'start': 0, 'text': 'Δοκιμή.'}],
                    lambda *_: {'done': True, 'done_reason': 'length', 'message': {'content': RAW}}, events)
    assert [r['phase'] for r in events] == ['direct', 'unload']


def test_english_protocol_unchanged(monkeypatch):
    events = []
    with candidate():
        run_summary(monkeypatch, 'en', [{'start': 0, 'text': 'A test.'}],
                    lambda *_: result(summary='A test.', key_points=['A test.'], chapter_title='Test'), events)
    assert 'format' in events[0]['request'] and not plain_direct_request(events[0]['request'])
