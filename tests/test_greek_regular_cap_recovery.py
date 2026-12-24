"""Replay the actual two Ministral map replies; all later replies are synthetic."""
from copy import deepcopy
import json
import hashlib
from pathlib import Path

import enhancements as e
import evaluate_summary_quality as qa
import pytest
from test_greek_summary_extractive_recovery import exposed_case
from test_greek_summary_length_recovery import result, length_failure, run_summary, source

FIXTURE = Path(__file__).parent / 'fixtures' / 'ministral_greek_regular_cap.json'


def test_actual_second_map_normal_stop_at_cap_uses_existing_single_recovery(monkeypatch):
    captured = json.loads(FIXTURE.read_text(encoding='utf-8'))['requests']
    case = exposed_case()
    segments = deepcopy(case['segments'])
    chunks = e._summary_source_chunks(segments, source_language='el')
    events = []
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', 'ministral-3:3b')
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_THREADS', '4')
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_RETAIN_MODELS', raising=False)
    truncated = json.loads(captured[1]['response_json']['message']['content'])['notes']
    assert len(truncated) == 420 and truncated.endswith('δεν θα γ')

    def transport(path, request, *, timeout):
        assert path == '/api/chat'
        control = e.is_ollama_control_request(request)
        phase = qa.summary_request_phase(request, control=control)
        previous = [event for event in events if event['kind'] == 'inference']
        if control:
            reply = {'done': True, 'done_reason': 'unload'}
        elif len(previous) < 2:
            original = captured[len(previous)]
            request_hash = hashlib.sha256(json.dumps(request, ensure_ascii=False, sort_keys=True,
                                                    separators=(',', ':')).encode()).hexdigest()
            assert request_hash == original['request_sha256'] and timeout == original['timeout_seconds']
            reply = deepcopy(original['response_json'])
        elif phase == 'map':
            if len(previous) == 2:
                assert request['messages'][1] == previous[1]['request']['messages'][1]
            choices = request['format']['properties']['notes'].get('enum')
            reply = result(notes=choices[0] if choices else 'Η Δανάη διάβασε ένα λανθασμένο συμπέρασμα, όχι απόφαση.',
                           chapter_title='Φωτογραφικό αρχείο')
        elif phase == 'reduce':
            assert truncated not in request['messages'][1]['content']
            reply = result(notes=['Συνοπτική σημείωση.'])
        else:
            assert phase == 'synthesis' and truncated not in request['messages'][1]['content']
            reply = result(summary='Συνοπτική δοκιμή.', key_points=['Δοκιμή.'])
        events.append({'kind': 'control' if control else 'inference', 'phase': phase,
                       'request': deepcopy(request), 'timeout_seconds': timeout,
                       'response_json': deepcopy(reply), 'response_evidence_available': True})
        return reply

    monkeypatch.setattr(e, 'local_ollama_json', transport)
    summary = e.summarize_segments(segments, 'el')
    inference = [event for event in events if event['kind'] == 'inference']
    assert sum(event['phase'] == 'map' for event in inference) == len(chunks) + 1
    assert all(event['request']['options']['num_predict'] == 384 for event in inference[:-1])
    assert [chapter['start'] for chapter in summary['chapters']] == [group[0]['start'] for group in chunks]
    assert segments == case['segments'] and events[-1]['phase'] == 'unload'
    effective = qa.effective_summary_requests(case, events, chunks)
    assert qa.source_requests_preserve_source(case, chunks, events)
    assert qa.synthesis_inputs_preserved(chunks, effective)
    for mutation in ('complete', 'short', 'missing_evidence', 'different_source', 'different_budget', 'same_schema', 'wrong_model'):
        bad = deepcopy(events)
        calls = [event for event in bad if event['kind'] == 'inference']
        if mutation == 'complete':
            calls[1]['response_json'] = result(notes=truncated[:-1]+'.', chapter_title='Αρχείο')
        elif mutation == 'short':
            calls[1]['response_json'] = result(notes=truncated[:-1], chapter_title='Αρχείο')
        elif mutation == 'missing_evidence':
            calls[1]['response_evidence_available'] = False
        elif mutation == 'different_source':
            calls[2]['request']['messages'][1]['content'] += ' changed'
        elif mutation == 'different_budget':
            calls[2]['request']['options']['num_predict'] += 1
        elif mutation == 'same_schema':
            calls[2]['request']['format'] = deepcopy(calls[1]['request']['format'])
        else:
            calls[2]['request']['model'] = 'another-model'
        assert not qa.source_requests_preserve_source(case, chunks, bad), mutation


@pytest.mark.parametrize('second_failure', ['length', 'compact_cap'])
def test_greek_regular_cap_spends_existing_recovery_only_once(monkeypatch, second_failure):
    events = []
    def respond(phase, request):
        assert phase == 'map'
        if not events:
            return result(notes='α'*420, chapter_title='Αρχείο')
        assert request['format']['properties']['notes']['maxLength'] == 220
        return length_failure() if second_failure == 'length' else result(notes='α'*220, chapter_title='Αρχείο')
    with pytest.raises(e.EnhancementError):
        run_summary(monkeypatch, 'el', source(), respond, events)
    assert sum(event['kind'] == 'inference' for event in events) == 2
    assert events[-1]['phase'] == 'unload'
