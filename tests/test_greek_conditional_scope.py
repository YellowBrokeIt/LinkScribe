"""Exact native workshop replay and conservative source-bound scope controls."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

import enhancements as e
import evaluate_summary_quality as qa
import pytest

FIXTURE = Path(__file__).parent / 'fixtures' / 'summary_workshop_scope_3a3aa27.json'
CAPTURE = json.loads(FIXTURE.read_text(encoding='utf-8'))
CASE = next(case for case in json.loads((FIXTURE.parent / 'summary_quality_cases.json').read_text(encoding='utf-8'))['cases']
            if case['id'] == CAPTURE['case_id'])
CONDITION = 'ο προμηθευτής δεν επιβεβαιώσει τη διαθεσιμότητα'
SOURCE = f'Αν {CONDITION}, η παράδοση των δύο ποδηλάτων θα αναβληθεί.'
BAD = 'θα αναβληθεί η παράδοση αν ο προμηθευτής δεν επιβεβαιώσει διαθεσιμότητα.'
GOOD = BAD.replace('η παράδοση', 'η παράδοση των δύο ποδηλάτων')


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def test_exact_native_scope_replay(monkeypatch, tmp_path):
    case = deepcopy(CASE)
    source = case['segments']
    assert digest(source) == CAPTURE['chunker_input_sha256']
    chunks = e._summary_source_chunks(source, source_language='el')
    events = []
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', 'qwen3:4b')
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_THREADS', '4')
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_SUMMARY_MODEL', raising=False)
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_RETAIN_MODELS', raising=False)

    def transport(path, request, *, timeout):
        assert path == '/api/chat'
        control = e.is_ollama_control_request(request)
        captured = CAPTURE['events'][len(events)]
        phase = qa.summary_request_phase(request, control=control)
        assert phase == captured['phase'] and timeout == captured['timeout_seconds']
        assert digest(request) == captured['request_sha256']
        reply = deepcopy(captured['response_json'])
        events.append({'kind': 'control' if control else 'inference', 'phase': phase,
                       'request': deepcopy(request), 'timeout_seconds': timeout,
                       'response_json': deepcopy(reply), 'response_evidence_available': True})
        return reply

    monkeypatch.setattr(e, 'local_ollama_json', transport)
    saved = e.summarize_segments(source, 'el')
    original = CAPTURE['original_saved_summary']
    assert original['summary'].count(BAD) == 1 and original['key_points'][3].endswith(BAD)
    expected = deepcopy(original)
    expected['summary'] = expected['summary'].replace(BAD, GOOD)
    expected['key_points'][3] = expected['key_points'][3].replace(BAD, GOOD)
    total = '€39.60 για όλα τα καλώδια'
    qualified = total + ' μαζί (όχι για κάθε ποδήλατο)'
    expected['summary'] = expected['summary'].replace(total, qualified)
    expected['key_points'][3] = expected['key_points'][3].replace(total, qualified)
    assert saved == expected and source == CASE['segments']
    assert len(events) == 2 and events[-1]['phase'] == 'unload'
    assert len(saved['summary']) <= len(' '.join(s['text'] for s in source)) * 3 // 4
    assert qa.source_requests_preserve_source(case, chunks, events)
    effective = qa.effective_summary_requests(case, events, chunks)
    assert qa.indexed_greek_projection_preserved(case, chunks, effective, saved)
    for tampered in (original, {**saved, 'summary': saved['summary'].replace('δύο ποδηλάτων', 'έξι ποδηλάτων')},
                     {**saved, 'key_points': original['key_points']}):
        assert not qa.indexed_greek_projection_preserved(case, chunks, effective, tampered)
    import library
    import library_backup
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'original.sqlite3')
    library.save('c' * 32, 'owned-summary-case:' + case['id'], case['id'], 'el', 'owned_test_text', source, summary=saved)
    assert library.get('c' * 32)['summary'] == saved
    backup, count = library_backup.make_backup()
    assert count == 1
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'restored.sqlite3')
    library_backup.restore_backup(backup)
    restored = library.get('c' * 32)
    assert restored['summary'] == saved and restored['segments'] == source


@pytest.mark.parametrize('source,sentences,expected', [
    (SOURCE, [BAD], [GOOD]),
    (SOURCE, ['Η παράδοση θα αναβληθεί αν ' + CONDITION + '.'], ['Η παράδοση των δύο ποδηλάτων θα αναβληθεί αν ' + CONDITION + '.']),
    (SOURCE, [GOOD], [GOOD]),
    (SOURCE, [BAD.replace('δεν επιβεβαιώσει', 'επιβεβαιώσει')], [BAD.replace('δεν επιβεβαιώσει', 'επιβεβαιώσει')]),
    (SOURCE, [BAD.replace('προμηθευτής', 'πελάτης')], [BAD.replace('προμηθευτής', 'πελάτης')]),
    (SOURCE, [BAD.replace('η παράδοση', 'η συνάντηση')], [BAD.replace('η παράδοση', 'η συνάντηση')]),
    (SOURCE, [BAD.replace('θα αναβληθεί', 'αναβλήθηκε')], [BAD.replace('θα αναβληθεί', 'αναβλήθηκε')]),
    (SOURCE, ['Δεν ' + BAD], ['Δεν ' + BAD]),
    (SOURCE, ['Ίσως, ' + BAD], ['Ίσως, ' + BAD]),
    (SOURCE, ['Αν ισχύει η δήλωση, ' + BAD], ['Αν ισχύει η δήλωση, ' + BAD]),
    (SOURCE, ['«' + BAD + '»'], ['«' + BAD + '»']),
    (SOURCE, [BAD[:-1] + ';'], [BAD[:-1] + ';']),
    ('«' + SOURCE + '»', [BAD], [BAD]),
    (SOURCE + ' ' + SOURCE, [BAD], [BAD]),
    (SOURCE + ' Η συνάντηση θα αναβληθεί.', [BAD], [BAD]),
    (SOURCE, [BAD, 'Η συνάντηση θα αναβληθεί.'], [BAD, 'Η συνάντηση θα αναβληθεί.']),
    (SOURCE.replace(' των δύο ποδηλάτων', ''), [BAD], [BAD]),
    (SOURCE.replace('των δύο ποδηλάτων', 'των Three Bikes'), [BAD], [BAD]),
])
def test_scope_restoration_requires_unique_exact_binding(source, sentences, expected):
    original = deepcopy(sentences)
    assert e._restore_greek_conditional_scope([source], sentences) == expected
    assert qa.expected_greek_conditional_scope([source], sentences) == expected
    assert sentences == original


def test_scope_must_be_contained_within_one_turn():
    first, second = SOURCE.split(", ")
    turns = [first + ",", second]
    assert e._restore_greek_conditional_scope(turns, [BAD]) == [BAD]
    assert qa.expected_greek_conditional_scope(turns, [BAD]) == [BAD]


def test_scope_restoration_cannot_exceed_original_aggregate_limit(monkeypatch):
    from test_greek_summary_length_recovery import run_summary, result
    fields = json.loads(CAPTURE['events'][0]['response_json']['message']['content'])
    limit = len(' '.join(s['text'] for s in CASE['segments'])) * 3 // 4
    remaining = limit - len(' '.join(fields['sentences']))
    fields['sentences'][0] = fields['sentences'][0][:-1] + ' ' + 'α' * (remaining - 1) + '.'
    assert len(' '.join(fields['sentences'])) == limit
    calls = []
    with pytest.raises(e.EnhancementError, match='oversized direct summary'):
        run_summary(monkeypatch, 'el', deepcopy(CASE['segments']), lambda *_: result(**fields), calls)
    assert [event['phase'] for event in calls] == ['direct', 'unload']
    chunks = e._summary_source_chunks(CASE['segments'], source_language='el')
    hypothetical = {'summary': ' '.join(fields['sentences']), 'key_points': fields['sentences'],
                    'chapters': [{'start': CASE['segments'][0]['start'], 'title': fields['chapter_title']}]}
    assert not qa.indexed_greek_projection_preserved(CASE, chunks, calls[:1], hypothetical)
