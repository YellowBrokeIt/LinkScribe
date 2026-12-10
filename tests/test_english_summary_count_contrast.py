"""Preserve an actual omitted earlier count contrast without widening the request."""
from copy import deepcopy
import json
from pathlib import Path

import enhancements as e
import evaluate_summary_quality as qa
import pytest
from test_english_summary_fact_recovery import ACTUAL_NOTE, ACTUAL_TITLE, result

# Actual map replies at 2f99ef4, artifact 16435644198. Final reply is synthetic.
MAPS = [
    (ACTUAL_NOTE, ACTUAL_TITLE),
    (['Nadia proposed East Hall on 14 September for 36 visitors but details are provisional due to unconfirmed building manager.', 'Harun handles venue checks, Erin manages budget with receipts, Celeste reviews volunteer instructions, none transfer borrowed game rights.', 'Club must return borrowed game boxes with pieces and instructions, no ownership transfer for borrowed games.'], ACTUAL_TITLE),
    (['Several neighbours had offered to lend games with boxes containing many small pieces.', 'Volunteers would count pieces when accepting and returning loans to verify contents.', "Photographs could help check contents but wouldn't prove missing pieces were lost during the event."], 'Game Lending Verification Process'),
    (['The briefing explained welcoming unfamiliar visitors through instruction or demonstration with spare pieces.', 'Volunteers must request permission before handling visitor cards or moving pieces on their behalf.', 'The goal was to assist without dictating gameplay, preserving individual player choices.'], 'Welcome Protocols and Player Autonomy'),
    (['The event has no entry fee but allows visitors to bring their own refreshments.', 'Organisers did not decide to collect a donation at the door for this meeting.', "Future fundraising events require separate announcements and accounting arrangements per Erin's statement."], 'Event Financials and Venue Constraints'),
    (['The team had not fixed the opening hour.', 'Nadia rejected a draft timetable presented as a final public schedule.', 'East Hall was unavailable on the proposed date, but West Hall was available on 21 September with 28 visitors capacity instead of 36.'], 'Venue Confirmation and Timetable Adjustments'),
    (['The final public plan became West Hall on 21 September with capacity for 28 visitors.', 'The €180 spending limit remained unchanged and the event had no entry fee.', 'Celeste would ask confirmed volunteers to review the revised room layout and shifts after the meeting.'], 'Final Venue and Financial Decisions'),
]
SENTENCE = 'Celeste had received six definite offers and four expressions of interest.'
ADDITION = '\n\n[Src] [270.5s] [speaker="Speaker 2"] ' + SENTENCE


def test_actual_map_notes_keep_earlier_exact_count_contrast(monkeypatch):
    cases = json.loads((Path(__file__).parent / 'fixtures/summary_quality_cases.json').read_text(encoding='utf-8'))['cases']
    case = next(c for c in cases if c['id'] == 'summary-long-en-board-game-day')
    source = deepcopy(case['segments'])
    chunks = e._summary_source_chunks(source, source_language='en')
    events = []
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', 'qwen3:4b')
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_THREADS', '4')
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_SUMMARY_MODEL', raising=False)
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_RETAIN_MODELS', raising=False)

    def transport(path, request, *, timeout):
        control = e.is_ollama_control_request(request)
        phase = qa.summary_request_phase(request, control=control)
        if control:
            reply = {'done': True, 'done_reason': 'unload'}
        elif phase == 'map':
            note, title = MAPS[sum(event['phase'] == 'map' for event in events)]
            reply = result(notes=note, chapter_title=title)
        else:
            assert phase == 'synthesis'
            assert request['messages'][-1]['content'].endswith(ADDITION)
            assert len(request['messages'][-1]['content'].encode()) == 3199
            assert '[Src] marks an earlier verbatim transcript excerpt' in request['messages'][0]['content']
            reply = result(summary='Synthetic summary.', key_points=['Synthetic point.'])
        events.append({'kind': 'control' if control else 'inference', 'phase': phase,
                       'request': deepcopy(request), 'timeout_seconds': timeout,
                       'response_json': deepcopy(reply), 'response_evidence_available': True})
        return reply

    monkeypatch.setattr(e, 'local_ollama_json', transport)
    e.summarize_segments(source, 'en')
    assert source == case['segments'] and len(events) == 12 and events[-1]['phase'] == 'unload'
    effective = qa.effective_summary_requests(case, events, chunks)
    assert qa.source_requests_preserve_source(case, chunks, events)
    assert qa.synthesis_inputs_preserved(chunks, effective)
    for wrong in ('', ADDITION.replace('four', 'five'), ADDITION.replace('Speaker 2', 'Speaker 1')):
        bad = deepcopy(effective)
        bad[-1]['request']['messages'][-1]['content'] = bad[-1]['request']['messages'][-1]['content'].replace(ADDITION, wrong)
        assert not qa.synthesis_inputs_preserved(chunks, bad)


@pytest.mark.parametrize('kind', ['exact', 'digit', 'already_present', 'over_budget', 'quoted', 'ambiguous', 'split', 'noncontrast', 'closing_only'])
def test_source_count_supplement_conservative(kind):
    part = {'start': 270.5, 'source_index': 0, 'speaker': 'Speaker 2', 'text': SENTENCE}
    closing = {'start': 300, 'source_index': 1, 'text': 'Closing.'}
    chunks = [[part], [closing]]
    text = 'Existing notes and original closing source.'
    if kind == 'digit':
        part['text'] = 'Celeste had received 6 confirmed offers and 4 expressions of interest.'
    elif kind == 'already_present':
        text += SENTENCE.upper()
    elif kind == 'over_budget':
        text = 'x' * 3088
    elif kind == 'quoted':
        part['text'] = 'A false example: “' + SENTENCE + '”'
    elif kind == 'ambiguous':
        chunks[0].append({**part, 'source_index': 2, 'start': 280})
    elif kind == 'split':
        chunks[0].append({**part, 'text': 'Other fragment.'})
    elif kind == 'noncontrast':
        part['text'] = SENTENCE.replace('definite offers', 'confirmed shifts')
    elif kind == 'closing_only':
        chunks = [[closing], [part]]
    updated, added = e._supplement_english_count_contrast(text, chunks)
    assert added == (kind in {'exact', 'digit'})
    assert updated.startswith(text)
    assert updated == (text + '\n\n[Src] ' + e._summary_prefix(part) + part['text'] if added else text)
