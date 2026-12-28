"""Native capture replay and conservative source binding; not semantic approval."""
from copy import deepcopy
import gzip
import hashlib
import json
from pathlib import Path

import enhancements as e
import evaluate_summary_quality as qa
import pytest
from test_greek_closing_source import (EARLIER_LABEL, VOLUNTEER, digest, qualification_excerpt,
                                       assert_prefill_replay_request, assert_prefill_replay_rejects_drift,
                                       duplicate_count_excerpt, pending_consent_excerpt, repudiated_quote_excerpt, unaccepted_estimate_excerpt)


FIXTURE = Path(__file__).parent / 'fixtures' / 'summary_long_greek_3a3aa27.json.gz'
CAPTURE = json.loads(gzip.decompress(FIXTURE.read_bytes()))
CASE = next(case for case in json.loads((FIXTURE.parent / 'summary_quality_cases.json').read_text(encoding='utf-8'))['cases']
            if case['id'] == CAPTURE['case_id'])
SPEECH = VOLUNTEER.split('] ', 2)[2]


def test_exact_latest_native_capture_preserves_lost_context(monkeypatch, tmp_path):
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
        phase = qa.summary_request_phase(request, control=control)
        captured = CAPTURE['events'][len(events)]
        assert phase == captured['phase'] and timeout == captured['timeout_seconds']
        index = len(events)
        assert_prefill_replay_request(request, captured, index)
        if index == 31:
            assert_prefill_replay_rejects_drift(request, captured, index)
        response = deepcopy(captured['response_json'])
        events.append({'kind': 'control' if control else 'inference', 'phase': phase,
                       'request': deepcopy(request), 'timeout_seconds': timeout,
                       'response_json': deepcopy(response), 'response_evidence_available': True})
        return response

    monkeypatch.setattr(e, 'local_ollama_json', transport)
    saved = e.summarize_segments(source, 'el')
    assert len(events) == len(CAPTURE['events']) == 33
    assert source == CASE['segments']
    assert events[12]['phase'] == 'map' and VOLUNTEER == json.loads(events[12]['response_json']['message']['content'])['notes']
    final_input = events[-2]['request']['messages'][-1]['content']
    assert SPEECH not in final_input and SPEECH in events[19]['request']['messages'][-1]['content']
    prior = deepcopy(CAPTURE['original_saved_summary'])
    assert prior['chapters'][0]['title'].endswith('συλλόγ')
    prior['chapters'][0]['title'] += 'ου'
    prior['summary'] += EARLIER_LABEL + VOLUNTEER + qualification_excerpt(case) + duplicate_count_excerpt(case) + pending_consent_excerpt(case) + repudiated_quote_excerpt(case) + unaccepted_estimate_excerpt(case)
    assert saved == prior
    assert qa.source_requests_preserve_source(case, chunks, events)
    effective = qa.effective_summary_requests(case, events, chunks)
    assert qa.synthesis_inputs_preserved(chunks, effective)
    assert qa.greek_closing_source_projection_preserved(case, chunks, effective, saved)
    for wrong in (saved['summary'].replace(EARLIER_LABEL + VOLUNTEER, '', 1),
                  saved['summary'].replace(qualification_excerpt(case), '', 1),
                  saved['summary'].replace(duplicate_count_excerpt(case), '', 1),
                  saved['summary'].replace(pending_consent_excerpt(case), '', 1),
                  saved['summary'].replace(repudiated_quote_excerpt(case), '', 1),
                  saved['summary'].removesuffix(unaccepted_estimate_excerpt(case)),
                  saved['summary'].replace('δεν είχε ακόμη γίνει δεκτή', 'είχε ήδη γίνει δεκτή'),
                  saved['summary'].replace('[270.5s]', '[271.5s]'),
                  saved['summary'].replace('[45.5s] [speaker="Speaker 1"]', '[45.5s] [speaker="Speaker 2"]'),
                  saved['summary'].replace('[810.5s]', '[811.5s]'),
                  saved['summary'].replace('Άλλοι τρεις', 'Άλλοι τέσσερις'),
                  saved['summary'].replace('[630.5s]', '[675.5s]'),
                  saved['summary'].replace('[630.5s] [speaker="Speaker 1"]', '[630.5s] [speaker="Speaker 2"]'),
                  saved['summary'].replace(EARLIER_LABEL, '\n\n')):
        assert not qa.greek_closing_source_projection_preserved(case, chunks, effective, {**saved, 'summary': wrong})

    # No ASR or model dependency is required to exercise real persistent storage.
    import library
    import library_backup
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'original.sqlite3')
    library.save('b' * 32, 'owned-summary-case:' + case['id'], case['id'], 'el', 'owned_test_text', source, summary=saved)
    assert library.get('b' * 32)['summary'] == saved
    backup, count = library_backup.make_backup()
    assert count == 1
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'restored.sqlite3')
    library_backup.restore_backup(backup)
    restored = library.get('b' * 32)
    assert restored['summary'] == saved and restored['segments'] == source


@pytest.mark.parametrize('mode', ['exact', 'digit', 'already_in_input', 'already_in_summary', 'quoted', 'wrong_speaker',
                                  'ambiguous', 'ambiguous_closing', 'split', 'closing_only', 'not_selected',
                                  'not_confirmed', 'no_pending', 'over_budget', 'saved_limit'])
def test_only_unique_complete_admitted_lost_earlier_context(mode):
    speech = SPEECH
    if mode == 'digit':
        speech = speech.replace('Δύο', '2').replace('τρεις', '3')
    elif mode == 'not_confirmed':
        speech = speech.replace('είχαν επιβεβαιώσει', 'δεν είχαν επιβεβαιώσει')
    elif mode == 'no_pending':
        speech = speech.replace('αλλά δεν είχαν', 'και είχαν')
    elif mode == 'over_budget':
        speech = speech.replace('στην υποδοχή', 'στην υποδοχή ' + 'α' * 100)
    part = {'start': 630.5, 'source_index': 0, 'speaker': 'Speaker 1', 'text': speech + ' Θα ακολουθούσε ενημέρωση.'}
    closing = {'start': 855.5, 'source_index': 1, 'speaker': 'Speaker 2', 'text': 'Η τελική απόφαση εκκρεμεί.'}
    chunks = [[part], [closing]]
    summary, final_input = 'Περιγραφή.', 'Σημειώσεις.'
    if mode == 'quoted':
        part['text'] = '«' + part['text'] + '»'
    if mode == 'ambiguous':
        chunks[0].append({**part, 'start': 650.5, 'source_index': 2})
    if mode == 'ambiguous_closing':
        chunks[1].append({**part, 'start': 860.5, 'source_index': 2})
    if mode == 'split':
        chunks[0].append({**part, 'text': 'Άλλο τμήμα.'})
    if mode == 'closing_only':
        chunks = [[closing], [part]]
    if mode == 'already_in_input':
        final_input += speech.upper()
    if mode == 'already_in_summary':
        summary += speech.upper()
    if mode == 'saved_limit':
        summary = 'α' * 12000
    raw = e._summary_prefix(part) + speech
    note = e._compact_selected_note_text(raw)
    if mode == 'wrong_speaker':
        note = note.replace('Speaker 1', 'Speaker 2')
    selections = [] if mode == 'not_selected' else [(note, speech, part['text'])]
    before = deepcopy((chunks, selections))
    actual = e._retain_lost_greek_volunteer_context(summary, chunks, selections, final_input)
    assert actual == (summary + EARLIER_LABEL + raw if mode in {'exact', 'digit'} else summary)
    assert (chunks, selections) == before
