"""Actual structural-pass replay and narrow total-versus-unit source projection."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

import enhancements as e
import evaluate_summary_quality as qa
import pytest
from test_greek_summary_length_recovery import run_summary, result

FIXTURE = Path(__file__).parent / 'fixtures' / 'summary_workshop_financial_scope_c52873f.json'
CAPTURE = json.loads(FIXTURE.read_text(encoding='utf-8'))
CASE = next(case for case in json.loads((FIXTURE.parent / 'summary_quality_cases.json').read_text(encoding='utf-8'))['cases']
            if case['id'] == CAPTURE['case_id'])
SOURCE = 'Η προσφορά που συζητήθηκε ήταν €39.60 για όλα τα καλώδια μαζί, όχι για κάθε ποδήλατο.'
BAD = 'Η προσφορά €39.60 για όλα τα καλώδια δεν έχει πληρωθεί.'
HEAD = '€39.60 για όλα τα καλώδια'
QUALIFIED = HEAD + ' μαζί (όχι για κάθε ποδήλατο)'
GOOD = BAD.replace(HEAD, QUALIFIED)


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def test_exact_native_financial_scope_replay(monkeypatch, tmp_path):
    source = deepcopy(CASE['segments'])
    assert digest(source) == CAPTURE['chunker_input_sha256']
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
    assert original['summary'].count(HEAD) == 1 and 'όχι για κάθε ποδήλατο' not in original['summary']
    expected = deepcopy(original)
    expected['summary'] = expected['summary'].replace(HEAD, QUALIFIED)
    expected['key_points'][3] = expected['key_points'][3].replace(HEAD, QUALIFIED)
    assert saved == expected and source == CASE['segments']
    assert len(events) == 2 and events[-1]['phase'] == 'unload'
    assert len(original['summary']) == 616 and len(saved['summary']) == 645
    assert len(saved['summary']) <= len(' '.join(s['text'] for s in source)) * 3 // 4 == 654
    chunks = e._summary_source_chunks(source, source_language='el')
    assert qa.source_requests_preserve_source(CASE, chunks, events)
    effective = qa.effective_summary_requests(CASE, events, chunks)
    assert qa.indexed_greek_projection_preserved(CASE, chunks, effective, saved)
    for tampered in (original, {**saved, 'summary': saved['summary'].replace('όχι για κάθε ποδήλατο', 'για κάθε ποδήλατο')},
                     {**saved, 'key_points': original['key_points']}):
        assert not qa.indexed_greek_projection_preserved(CASE, chunks, effective, tampered)
    import library
    import library_backup
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'original.sqlite3')
    library.save('d' * 32, 'owned-summary-case:' + CASE['id'], CASE['id'], 'el', 'owned_test_text', source, summary=saved)
    assert library.get('d' * 32)['summary'] == saved
    backup, count = library_backup.make_backup()
    assert count == 1
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'restored.sqlite3')
    library_backup.restore_backup(backup)
    restored = library.get('d' * 32)
    assert restored['summary'] == saved and restored['segments'] == source


@pytest.mark.parametrize('source,output,expected', [
    (SOURCE, BAD, GOOD),
    (SOURCE, BAD.replace('καλώδια', 'καλώδια μαζί'), GOOD),
    (SOURCE, 'Η προσφορά ήταν ' + HEAD + '.', 'Η προσφορά ήταν ' + QUALIFIED + '.'),
    (SOURCE, GOOD, GOOD),
    (SOURCE, BAD.replace('€39.60', '€39.61'), BAD.replace('€39.60', '€39.61')),
    (SOURCE, BAD.replace('€39.60', '$39.60'), BAD.replace('€39.60', '$39.60')),
    (SOURCE, BAD.replace('καλώδια', 'ποδήλατα'), BAD.replace('καλώδια', 'ποδήλατα')),
    (SOURCE, BAD.replace('για όλα τα καλώδια', 'για κάθε ποδήλατο'), BAD.replace('για όλα τα καλώδια', 'για κάθε ποδήλατο')),
    (SOURCE, BAD.replace('καλώδια', 'καλώδια ανά ποδήλατο'), BAD.replace('καλώδια', 'καλώδια ανά ποδήλατο')),
    (SOURCE, 'Δεν ισχύει ότι ' + BAD, 'Δεν ισχύει ότι ' + BAD),
    (SOURCE, BAD[:-1] + ';', BAD[:-1] + ';'),
    (SOURCE, '«' + BAD + '»', '«' + BAD + '»'),
    ('«' + SOURCE + '»', BAD, BAD),
    (SOURCE + ' ' + SOURCE, BAD, BAD),
    (SOURCE + ' Η νέα προσφορά ήταν €40.', BAD, BAD),
    (SOURCE.replace('όχι για κάθε', 'και για κάθε'), BAD, BAD),
    (SOURCE.replace('μαζί, όχι για κάθε ποδήλατο', 'μαζί'), BAD, BAD),
    (SOURCE.replace('ήταν', 'δεν ήταν'), BAD, BAD),
    (SOURCE.replace('ποδήλατο', 'ποδήλατο;'), BAD, BAD),
    (SOURCE.replace('€39.60', '€39.600'), BAD, BAD),
    (SOURCE.replace('ποδήλατο', 'bike'), BAD, BAD),
    (SOURCE, BAD.replace('δεν έχει πληρωθεί', 'δεν είναι σωστή'), BAD.replace('δεν έχει πληρωθεί', 'δεν είναι σωστή')),
    (SOURCE.replace('όλα τα καλώδια', 'όλες τις επισκευές'), BAD.replace('όλα τα καλώδια', 'όλες τις επισκευές'), GOOD.replace('όλα τα καλώδια', 'όλες τις επισκευές')),
    (SOURCE.replace('€39.60', '$100'), BAD.replace('€39.60', '$100'), GOOD.replace('€39.60', '$100')),
])
def test_exact_source_scope_only(source, output, expected):
    values = [output]
    assert e._restore_greek_financial_total_scope([source], values) == [expected]
    assert qa.expected_greek_financial_total_scope([source], values) == [expected]
    assert values == [output]


def test_ambiguity_across_turns_and_other_unit_claims():
    first, second = SOURCE.split(', ')
    for turns, sentences in [([first + ',', second], [BAD]), ([SOURCE], [BAD, BAD]),
                             ([SOURCE], [BAD, 'Το ποσό ισχύει ανά ποδήλατο.']),
                             ([SOURCE], [BAD, 'Άλλη προσφορά €20.'])]:
        assert e._restore_greek_financial_total_scope(turns, sentences) == sentences
        assert qa.expected_greek_financial_total_scope(turns, sentences) == sentences


def test_scope_insertion_does_not_bypass_length_gate(monkeypatch):
    source = deepcopy(CASE['segments'])
    fields = json.loads(CAPTURE['events'][0]['response_json']['message']['content'])
    # Synthetic extra prose fits before restoring total scope, but not after.
    fields['sentences'][0] = fields['sentences'][0][:-1] + ' για τους συμμετέχοντες.'
    before = e._restore_greek_conditional_scope([part['text'] for part in source], fields['sentences'])
    limit = len(' '.join(part['text'] for part in source)) * 3 // 4
    assert len(' '.join(before)) <= limit < len(' '.join(e._restore_greek_financial_total_scope([part['text'] for part in source], before)))
    calls = []
    with pytest.raises(e.EnhancementError, match='oversized direct summary'):
        run_summary(monkeypatch, 'el', source, lambda *_: result(**fields), calls)
    assert [event['phase'] for event in calls] == ['direct', 'unload']
    assert source == CASE['segments']
