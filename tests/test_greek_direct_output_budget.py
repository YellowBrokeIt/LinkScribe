"""Direct Greek generation bound experiment, not evidence of model compliance."""
from copy import deepcopy
import pytest
import enhancements as e
from test_greek_summary_length_recovery import evaluator, result, run_summary
from test_summary_title_only import SOURCE

GOOD = {'summary': 'Δύο συναντήσεις επιβεβαιώθηκαν. Η τρίτη εκκρεμεί.',
        'key_points': ['Η αίθουσα Β είναι η σωστή.', 'Δεν αποφασίστηκε διαδικτυακή συνάντηση.'],
        'chapter_title': 'Πρόγραμμα συναντήσεων'}


@pytest.mark.parametrize("language", ["el", "el-GR"])
def test_exact_direct_output_contract_and_source(monkeypatch, language):
    calls = []
    source = deepcopy(SOURCE)
    original = deepcopy(source)
    answer = run_summary(monkeypatch, language, source, lambda *_: result(**GOOD), calls)
    request = calls[0]['request']
    assert request['format'] == evaluator.expected_greek_direct_result_schema()
    assert request['options']['num_predict'] == 2048 and calls[0]['timeout_seconds'] == 240
    assert source == original and answer['key_points'] == GOOD['key_points']
    assert answer['chapters'][0]['title'] == GOOD['chapter_title']
    assert [r['phase'] for r in calls] == ['direct', 'unload']
    chunks = e._summary_source_chunks(source, source_language='el')
    case = {'segments': source, 'source_language': language}
    assert evaluator.source_requests_preserve_source(case, chunks, calls)
    bad = deepcopy(calls)
    bad[0]['request']['format']['properties']['summary']['maxLength'] = 421
    assert not evaluator.source_requests_preserve_source(case, chunks, bad)


@pytest.mark.parametrize('field,maximum', [('summary', 420), ('key_points', 160), ('chapter_title', 60)])
@pytest.mark.parametrize('delta', [0, 1])
def test_ignored_grammar_caps_are_rejected_without_retry_or_trimming(monkeypatch, field, maximum, delta):
    source = deepcopy(SOURCE)
    reply = deepcopy(GOOD)
    value = 'α' * (maximum + delta)
    reply[field] = [value] if field == 'key_points' else value
    calls = []
    with pytest.raises(e.EnhancementError, match='possibly truncated or over-limit'):
        run_summary(monkeypatch, 'el', source, lambda *_: result(**reply), calls)
    assert [r['phase'] for r in calls] == ['direct', 'unload'] and source == SOURCE
    assert not evaluator.greek_direct_result_contract(calls[0])


@pytest.mark.parametrize('language,text', [('en', 'a' * 400), ('el', 'α' * 319), (None, 'α' * 400)])
def test_other_direct_requests_unchanged(monkeypatch, language, text):
    calls = []
    run_summary(monkeypatch, language, [{'start': 0, 'text': text}], lambda *_: result(**GOOD), calls)
    assert calls[0]['request']['format'] == e._summary_result_schema(include_chapter=True)
    assert '35–45 words' not in calls[0]['request']['messages'][0]['content']
