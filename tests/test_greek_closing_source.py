"""Replay the first successful long Greek native run without changing inference."""
from copy import deepcopy
import gzip
import hashlib
import json
from pathlib import Path

import enhancements as e
import evaluate_summary_quality as qa
import pytest

FIXTURES = Path(__file__).parent / 'fixtures'
PREFIX = json.loads(gzip.decompress((FIXTURES / 'summary_quote_stall_7d554f9.json.gz').read_bytes()))
SUCCESS = json.loads((FIXTURES / 'summary_long_greek_success_98af7c3.json').read_text(encoding='utf-8'))
CASE = next(case for case in json.loads((FIXTURES / 'summary_quality_cases.json').read_text(encoding='utf-8'))['cases']
            if case['id'] == SUCCESS['case_id'])
LABEL = '\n\nΤελικό απόσπασμα πηγής (αυτούσιο, όχι περίληψη):\n'
EARLIER_LABEL = '\n\nΠρογενέστερο απόσπασμα πηγής (αυτούσιο, όχι περίληψη):\n'
VOLUNTEER = ('[630.5s] [speaker="Speaker 1"] Δύο εθελοντές είχαν επιβεβαιώσει ότι μπορούσαν να βοηθήσουν στην υποδοχή. '
             'Άλλοι τρεις είχαν εκφράσει ενδιαφέρον αλλά δεν είχαν απαντήσει για συγκεκριμένη ώρα.')


def qualification_excerpt(case):
    """Independent expectation from the immutable original source turn."""
    part = case['segments'][18]
    assert part['start'] == 810.5 and part['speaker'] == 'Speaker 2'
    assert part['text'].endswith('Το όριο των €215 παρέμενε ίδιο και καμία πληρωμή δεν είχε αναφερθεί.')
    return ('\n\nΔιευκρίνιση από την πηγή (αυτούσια, όχι περίληψη):\n'
            '[810.5s] [speaker="Speaker 2"] ' + part['text'])


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(',', ':')).encode()).hexdigest()


def test_actual_success_preserves_final_scope_and_assigned_actions(monkeypatch, tmp_path):
    case = deepcopy(CASE)
    source = case['segments']
    chunks = e._summary_source_chunks(source, source_language='el')
    events = []
    captured = PREFIX['events'] + SUCCESS['events']
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', 'qwen3:4b')
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_THREADS', '4')
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_SUMMARY_MODEL', raising=False)
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_RETAIN_MODELS', raising=False)

    def transport(path, request, *, timeout):
        assert path == '/api/chat'
        control = e.is_ollama_control_request(request)
        phase = qa.summary_request_phase(request, control=control)
        index = len(events)
        original = captured[index]
        assert phase == original['phase'] and timeout == original['timeout_seconds']
        assert digest(request) == original['request_sha256'], index
        reply = deepcopy(original['response_json'])
        events.append({'kind': 'control' if control else 'inference', 'phase': phase,
                       'request': deepcopy(request), 'timeout_seconds': timeout,
                       'response_json': deepcopy(reply), 'response_evidence_available': True})
        return reply

    monkeypatch.setattr(e, 'local_ollama_json', transport)
    saved = e.summarize_segments(source, 'el')
    original = deepcopy(SUCCESS['original_saved_summary'])
    assert original['chapters'][0]['title'].endswith('συλλόγ')
    original['chapters'][0]['title'] += 'ου'
    closing = qa.expected_source_request(chunks[-1])
    assert len(events) == len(captured) == 33 and events[-1]['phase'] == 'unload'
    assert '[Original closing transcript excerpt]' not in events[-2]['request']['messages'][-1]['content']
    assert source == CASE['segments']
    assert saved == {**original, 'summary': original['summary'] + LABEL + closing + EARLIER_LABEL + VOLUNTEER + qualification_excerpt(case)}
    assert 'δεν επέτρεπε αυτόματα να διανεμηθεί' in closing
    assert 'Ο Ευθύμης θα έλεγχε' in closing and 'παρέμεναν επόμενες ενέργειες.' in closing
    assert qa.source_requests_preserve_source(case, chunks, events)
    effective = qa.effective_summary_requests(case, events, chunks)
    assert qa.synthesis_inputs_preserved(chunks, effective)
    assert qa.greek_closing_source_projection_preserved(case, chunks, effective, saved)
    for wrong in (original['summary'], saved['summary'].removesuffix(qualification_excerpt(case)),
                  saved['summary'].replace('καμία πληρωμή', 'μία πληρωμή'),
                  saved['summary'].replace('Speaker 1', 'Speaker 2'),
                  saved['summary'].replace('54 εικόνες', '72 εικόνες'),
                  'Άλλη περίληψη.' + LABEL + closing):
        assert not qa.greek_closing_source_projection_preserved(case, chunks, effective,
                                                               {**saved, 'summary': wrong})
    # Exercise the unchanged saved summary shape with actual SQLite, all exports,
    # and a distinct database restored from an application-created backup.
    import app
    import io
    import library
    import library_backup
    import zipfile

    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'original.sqlite3')
    library.save('a' * 32, 'owned-summary-case:' + case['id'], case['id'], 'el',
                 'owned_test_text', source, summary=saved)
    record = library.get('a' * 32)
    assert record['summary'] == saved and record['segments'] == source
    exports = app._exports(record)
    assert json.loads(exports['summary.json']) == saved
    assert saved['summary'] in exports['summary.md'].decode('utf-8')
    with zipfile.ZipFile(io.BytesIO(exports['transcript.zip'])) as archive:
        assert archive.read('summary.json') == exports['summary.json']
        assert archive.read('summary.md') == exports['summary.md']
    backup, count = library_backup.make_backup()
    assert count == 1
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'restored.sqlite3')
    library_backup.restore_backup(backup)
    restored = library.get('a' * 32)
    assert restored['summary'] == saved and restored['segments'] == source
    assert app._exports(restored, include_zip=False) == {k: v for k, v in exports.items() if k != 'transcript.zip'}


@pytest.mark.parametrize('mode', ['exact', 'already_present', 'partial', 'large', 'empty', 'single', 'mixed'])
def test_bounded_source_only(mode):
    first = {'start': 0.0, 'source_index': 0, 'text': 'Πρώτο.'}
    last = {'start': 45.0, 'source_index': 1, 'speaker': 'Ομιλητής "Α"',
            'text': 'Η τελική απόφαση εκκρεμεί.'}
    summary = 'Σύντομη περιγραφή.'
    chunks = [[first], [last]]
    if mode == 'already_present':
        summary = last['text'].upper()
    elif mode == 'partial':
        chunks[0].append({**last, 'text': 'Προηγούμενο τμήμα. '})
    elif mode == 'large':
        last['text'] = 'α' * 801 + '.'
    elif mode == 'empty':
        last['text'] = '  '
    elif mode == 'single':
        chunks = [[last]]
    elif mode == 'mixed':
        chunks[-1].append({'start': 55.0, 'source_index': 2, 'text': 'Θα γίνει έλεγχος.'})
    before = deepcopy(chunks)
    result = e._retain_greek_closing_source(summary, chunks)
    expected = summary + LABEL + qa.expected_source_request(chunks[-1]) if mode in {'exact', 'mixed'} else summary
    assert result == expected and chunks == before


def test_does_not_exceed_public_summary_limit():
    chunks = [[{'start': 0.0, 'source_index': 0, 'text': 'Πρώτο.'}],
              [{'start': 45.0, 'source_index': 1, 'text': 'Τελευταίο.'}]]
    with pytest.raises(e.EnhancementError, match='summary limit'):
        e._retain_greek_closing_source('x' * 12000, chunks)
