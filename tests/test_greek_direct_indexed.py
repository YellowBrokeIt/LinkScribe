"""One-generation Greek direct summaries: structural controls, not inference."""
from copy import deepcopy
import json
from pathlib import Path

import pytest
import enhancements as e
import evaluate_summary_quality as evaluator
from test_greek_summary_length_recovery import run_summary, result

CASES = json.loads((Path(__file__).parent / 'fixtures/summary_quality_cases.json').read_text(encoding='utf-8'))['cases']
SOURCE_IDS = ('summary-el-workshop-counts', 'summary-el-quotation-and-correction')
FACTS = ['Δύο συναντήσεις επιβεβαιώθηκαν.', 'Η τρίτη περιμένει απάντηση.',
         'Θα δημοσιευτούν μόνο οι δύο επιβεβαιωμένες συναντήσεις.']
TITLE = 'Πρόγραμμα συναντήσεων'


def answer():
    return {'sentences': FACTS.copy(), 'key_points': [3, 1], 'chapter_title': TITLE}


@pytest.mark.parametrize('case_id', SOURCE_IDS)
def test_one_bounded_generation_and_independent_saved_projection(monkeypatch, case_id):
    case = deepcopy(next(c for c in CASES if c['id'] == case_id))
    source = case['segments']
    before, calls = deepcopy(source), []
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_THREADS', '4')
    fields = answer() if case_id == SOURCE_IDS[1] else {
        'sentences': ['Ελέγχθηκαν έξι ποδήλατα, αλλά μόνο τέσσερα ήταν έτοιμα.',
                      'Τα δύο άλλα χρειάζονται καλώδια.',
                      'Η Ευγενία θα ενημερώσει τους ιδιοκτήτες μόνο μετά τον νέο έλεγχο του Πέτρου.'],
        'key_points': [3, 1], 'chapter_title': 'Εργαστήριο ποδηλάτων'}
    facts, title = fields['sentences'], fields['chapter_title']
    output = run_summary(monkeypatch, 'el-GR', source,
                         lambda phase, req: result(**fields), calls)
    assert [c['phase'] for c in calls] == ['direct', 'unload']
    body = calls[0]['request']
    compact = case_id == SOURCE_IDS[1]
    assert body['options'] == {'temperature': 0, 'num_ctx': 8192, 'num_predict': 768 if compact else 1024, 'num_thread': 4}
    assert body['format'] == evaluator.expected_indexed_greek_schema(len(" ".join(part["text"] for part in source).strip()), compact_quote=compact)
    assert body['format']['properties']['key_points']['items']['type'] == 'integer'
    assert calls[0]['timeout_seconds'] == 240
    chunks = e._summary_source_chunks(source, source_language='el')
    assert evaluator.source_requests_preserve_source(case, chunks, calls)
    effective = evaluator.effective_summary_requests(case, calls, chunks)
    assert evaluator.indexed_greek_projection_preserved(case, chunks, effective, output)
    assert source == before
    assert output == {'summary': ' '.join(facts), 'key_points': [facts[2], facts[0]],
                      'chapters': [{'start': source[0]['start'], 'title': title}]}
    for key, changed in [('summary', facts[0]), ('key_points', facts),
                         ('chapters', [{'start': 99, 'title': title}])]:
        tampered = {**output, key: changed}
        assert not evaluator.indexed_greek_projection_preserved(case, chunks, effective, tampered)
    for field in ('num_predict', 'format', 'timeout'):
        tampered = deepcopy(calls)
        if field == 'num_predict':
            tampered[0]['request']['options']['num_predict'] = 2048
        elif field == 'format':
            tampered[0]['request']['format']['properties']['key_points']['items']['type'] = 'string'
        else:
            tampered[0]['timeout_seconds'] = 241
        assert not evaluator.source_requests_preserve_source(case, chunks, tampered)
    tampered = deepcopy(calls)
    tampered[0]['response_json']['message']['content'] = json.dumps({**fields, 'key_points': [True]})
    assert not evaluator.indexed_greek_projection_preserved(case, chunks, tampered[:1], output)


@pytest.mark.parametrize('positions', [[], [0], [4], [-1], [True], [1.0], ['1'], [1, 1],
                                       list(range(1, 10)), '1', None])
def test_invalid_references_rejected(positions):
    with pytest.raises(e.EnhancementError, match='indexed Greek'):
        e._project_greek_direct_indexed({**answer(), 'key_points': positions})


@pytest.mark.parametrize('sentences', [[], [None], ['.'], ['Η αίθουσα'], ['Η αίθουσα…'],
                                        ['Η αίθουσα….'], ['Η αίθουσα..'], ['α' * 239 + '.'],
                                        ['Η αίθουσα.\nΗ τρίτη.'], ['Από τα οποία δύο.'],
                                        ['Σύντομη πραγματολογική σύνοψη.'],
                                        ['Η αίθουσα.', 'Η ΑΊΘΟΥΣΑ!'], ['Α.'] * 13])
def test_invalid_or_duplicate_facts_rejected(sentences):
    with pytest.raises(e.EnhancementError):
        e._project_greek_direct_indexed({**answer(), 'sentences': sentences, 'key_points': [1]})


def test_rejects_old_shape_extra_fields_and_overlong_title():
    for bad in ({'summary': FACTS[0], 'key_points': [FACTS[0]], 'chapter_title': TITLE},
                {**answer(), 'unexpected': 'extra'}, {**answer(), 'chapter_title': 'α' * 121}):
        with pytest.raises(e.EnhancementError):
            e._project_greek_direct_indexed(bad)


def test_unicode_failure_is_not_saved(monkeypatch):
    case = deepcopy(next(c for c in CASES if c['id'] == SOURCE_IDS[0]))
    bad = {**answer(), 'sentences': [FACTS[0], 'Αυτό\ud800.', FACTS[2]]}
    monkeypatch.setattr(e, '_ollama', lambda payload: bad)
    with pytest.raises(e.EnhancementError, match='Unicode'):
        e.summarize_segments(case['segments'], 'el')


@pytest.mark.parametrize('case_id,positions,title', [
    (SOURCE_IDS[0], list(range(1, 9)), 'Επισκευή ποδηλάτων'),
    (SOURCE_IDS[1], [1, 3, 4, 6, 7, 8, 9, 10], 'Πρόγραμμα συναντήσεων'),
])
@pytest.mark.parametrize("variant", ["actual", "near"])
def test_actual_full_copy_and_counterfactual_near_copy(monkeypatch, case_id, positions, title, variant):
    # The actual 7b9e02c artifact 16357488213 returned every source sentence
    # verbatim in both cases (verified against its parsed response fields).
    # Removing a sentence is a synthetic near-copy, not a new inference.
    import re
    case = deepcopy(next(c for c in CASES if c['id'] == case_id))
    source = case['segments']
    before = deepcopy(source)
    sentences = re.split(r'(?<=[.!?;;])\s+', ' '.join(s['text'] for s in source))
    actual = {'sentences': sentences, 'key_points': positions, 'chapter_title': title}
    near = {**actual, 'sentences': sentences[1:], 'key_points': [1, 2]}
    fields, warning = ((actual, 'entire transcript') if variant == 'actual'
                       else (near, 'oversized direct summary'))
    calls = []
    with pytest.raises(e.EnhancementError, match=warning):
        run_summary(monkeypatch, 'el', source, lambda phase, req: result(**fields), calls)
    assert [c['phase'] for c in calls] == ['direct', 'unload']
    assert source == before
    chunks = e._summary_source_chunks(source, source_language='el')
    assert evaluator.source_requests_preserve_source(case, chunks, calls)
    effective = evaluator.effective_summary_requests(case, calls, chunks)
    projected = e._project_greek_direct_indexed(fields)
    saved = {'summary': projected['summary'], 'key_points': projected['key_points'],
             'chapters': [{'start': source[0]['start'], 'title': title}]}
    assert not evaluator.indexed_greek_projection_preserved(case, chunks, effective, saved)


@pytest.mark.parametrize('case_id', SOURCE_IDS)
def test_native_array_budget_and_ignoring_runtime(monkeypatch, case_id):
    # The exact fa95526 artifact returned 12/11 sentences (864/833 generated
    # tokens). Both development inputs now admit at most seven sentences.
    # The eight short sentences below are a synthetic response, not inference.
    case = deepcopy(next(c for c in CASES if c['id'] == case_id))
    source = case['segments']
    before = deepcopy(source)
    facts = ['Ο έλεγχος εκκρεμεί.', 'Η έγκριση εκκρεμεί.', 'Δεν έγινε παραγγελία.',
             'Η προσφορά δεν πληρώθηκε.', 'Η ημερομηνία δεν αποφασίστηκε.',
             'Το πρόγραμμα θα δημοσιευτεί.', 'Η ομάδα περιμένει απάντηση.',
             'Ο εισηγητής δεν έχει απαντήσει.']
    fields = {'sentences': facts, 'key_points': [1, 8], 'chapter_title': TITLE}
    events = []
    with pytest.raises(e.EnhancementError, match='too many indexed Greek'):
        run_summary(monkeypatch, 'el', source, lambda phase, req: result(**fields), events)
    assert [event['phase'] for event in events] == ['direct', 'unload']
    schema = events[0]['request']['format']['properties']
    limit = 5 if case_id == SOURCE_IDS[1] else 7
    assert schema['sentences']['maxItems'] == limit
    assert schema['key_points']['maxItems'] == limit
    assert schema['key_points']['items']['maximum'] == limit
    assert f'Έως {limit} διαφορετικές πλήρεις προτάσεις' in events[0]['request']['messages'][0]['content']
    assert len(' '.join(facts)) < len(' '.join(s['text'] for s in source)) * 3 // 4
    chunks = e._summary_source_chunks(source, source_language='el')
    effective = evaluator.effective_summary_requests(case, events, chunks)
    assert effective is not None
    hypothetical = {'summary': ' '.join(facts), 'key_points': [facts[0], facts[7]],
                    'chapters': [{'start': source[0]['start'], 'title': TITLE}]}
    assert not evaluator.indexed_greek_projection_preserved(case, chunks, effective, hypothetical)
    tampered = deepcopy(events)
    tampered[0]['request']['format']['properties']['sentences']['maxItems'] = 12
    assert not evaluator.source_requests_preserve_source(case, chunks, tampered)
    assert source == before


@pytest.mark.parametrize('source_length,expected', [(600, 5), (708, 5), (709, 5), (710, 6),
                                                     (859, 7), (872, 7), (1200, 8), (5000, 8)])
def test_indexed_sentence_budget_boundaries(source_length, expected):
    limit = e._greek_direct_sentence_limit(source_length)
    assert limit == expected
    assert e._greek_direct_indexed_schema(limit) == evaluator.expected_indexed_greek_schema(source_length)


def test_compact_quote_admits_prior_native_response_without_trimming(monkeypatch):
    # 644dd78, native artifact 17498704800, 568 generated tokens.
    # The earlier output is not semantic approval or fresh inference.
    case = deepcopy(next(c for c in CASES if c['id'] == SOURCE_IDS[1]))
    source = case['segments']
    before, calls = deepcopy(source), []
    raw = '''{
  "sentences": [
    "Η Αμαλία διαβάζει παλιό δείγμα ανακοίνωσης που περιγράφει ακύρωση συναντήσεων, ενώ εξηγεί ότι δεν αναφέρεται στην πραγματική κατάσταση.",
    "Επιβεβαιωμένες είναι δύο συναντήσεις, μία από τις οποίες θα γίνει στην αίθουσα Β, ενώ μία τρίτη περιμένει απάντηση από τον εισηγητή.",
    "Η εκκρεμής συνάντηση δεν έχει αποφασιστεί για μεταφορά στο διαδίκτυο, και δεν θα παρουσιαστεί ως ανακοίνωση διαδικτυακής συνάντησης.",
    "Η τελική απόφαση είναι να δημοσιευτεί μόνο το πρόγραμμα των δύο επιβεβαιωμένων συναντήσεων με σωστή αίθουσα Β, ενώ η τρίτη θα προστεθεί μετά την απάντηση του εισηγητή."
  ],
  "key_points": [
    1,
    2,
    3,
    4
  ],
  "chapter_title": "Αποφασισμένο πρόγραμμα συναντήσεων"
}'''
    import hashlib
    assert hashlib.sha256(raw.encode()).hexdigest() == '8ea49c67e1e5404e0fc3919f7bcfdbb0a9eac2b41d61257b8ea53c2277c7126f'
    response = {'done': True, 'done_reason': 'stop', 'eval_count': 568, 'message': {'content': raw}}
    saved = run_summary(monkeypatch, 'el', source, lambda *_: deepcopy(response), calls)
    fields = json.loads(raw)
    assert saved == {'summary': ' '.join(fields['sentences']), 'key_points': fields['sentences'],
                     'chapters': [{'start': 0.5, 'title': fields['chapter_title']}]}
    assert source == before and [c['phase'] for c in calls] == ['direct', 'unload']
    assert calls[0]['request']['options']['num_predict'] == 768
    assert calls[0]['request']['format']['properties']['sentences']['maxItems'] == 5
    chunks = e._summary_source_chunks(source, source_language='el')
    assert evaluator.source_requests_preserve_source(case, chunks, calls)
    effective = evaluator.effective_summary_requests(case, calls, chunks)
    assert evaluator.indexed_greek_projection_preserved(case, chunks, effective, saved)


@pytest.mark.parametrize('variant', ['length', 'six', 'timeout'])
def test_compact_quote_never_saves_partial_or_overcount_reply(monkeypatch, variant):
    source = deepcopy(next(c['segments'] for c in CASES if c['id'] == SOURCE_IDS[1]))
    before, calls = deepcopy(source), []
    def respond(phase, req):
        assert req['options']['num_predict'] == 768
        if variant == 'timeout':
            raise TimeoutError('Local Ollama request deadline expired.')
        if variant == 'length':
            return {'done': True, 'done_reason': 'length', 'message': {'content': '{"sentences": ['}}
        return result(sentences=FACTS + ['Η αίθουσα άλλαξε.', 'Ο εισηγητής απουσιάζει.', 'Το πρόγραμμα εκκρεμεί.'],
                      key_points=[1, 2], chapter_title=TITLE)
    with pytest.raises(e.EnhancementError, match='response limit|too many indexed Greek|240 seconds'):
        run_summary(monkeypatch, 'el', source, respond, calls)
    assert source == before and calls[-1]['phase'] == 'unload'
