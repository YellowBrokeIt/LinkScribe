"""Preserve an actual omitted earlier count contrast without widening the request."""
from copy import deepcopy
import json
from pathlib import Path

import enhancements as e
import evaluate_summary_quality as qa
import pytest
from test_english_summary_fact_recovery import ACTUAL_NOTE, ACTUAL_TITLE, result

# Actual map replies at 2f99ef4, artifact 16435644198, repeated at 28d3695.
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


# Actual final reply at 28d3695, artifact 16449882435. It omitted the
# count contrast despite receiving it verbatim in its 3199-byte request.
ACTUAL_FINAL = {
    "summary": "The event was moved from East Hall on 14 September (36 visitors) to West Hall on 21 September (28 visitors) after East Hall became unavailable. The €180 spending limit remains unchanged, no entry fee applies, and the event has no confirmed expenditure. Celeste will review revised room layout and shifts with confirmed volunteers. Harun will conduct access checks in West Hall. Nadia will update the unpublished notice before publication. The event has not yet occurred.",
    "key_points": [
        "The event was moved from East Hall on 14 September to West Hall on 21 September",
        "West Hall has a capacity of 28 visitors",
        "The €180 spending limit remains unchanged",
        "The event has no entry fee",
        "The actual expenditure remains unknown",
        "Celeste will review revised room layout and shifts with confirmed volunteers",
        "Harun will complete access checks in West Hall",
        "Nadia will update the unpublished notice before publication",
    ],
}
QUALIFICATION = 'An expression of interest was not a confirmed shift.'
CONTEXT = SENTENCE + ' ' + QUALIFICATION
PRESENTATION = '\n\nEarlier source excerpt (verbatim): ' + ADDITION.removeprefix('\n\n[Src] ') + ' ' + QUALIFICATION
ESTIMATE = '\n\nEarlier source excerpt (verbatim): [90.5s] [speaker="Speaker 1"] A preliminary equipment estimate was €146.20, but it had not yet been accepted and no money had been paid.'

CONSENT = '\n\nEarlier source excerpt (verbatim): [405.5s] [speaker="Speaker 2"] No general permission to publish a full recording was agreed.'


@pytest.mark.parametrize('extra_closing', [False, True])
@pytest.mark.parametrize('final', [ACTUAL_FINAL, {'summary': 'Synthetic summary.', 'key_points': ['Synthetic point.']},
                                  {'summary': SENTENCE, 'key_points': [SENTENCE]},
                                  {'summary': CONTEXT, 'key_points': [SENTENCE]}])
def test_actual_map_notes_keep_earlier_exact_count_contrast(monkeypatch, tmp_path, final, extra_closing):
    cases = json.loads((Path(__file__).parent / 'fixtures/summary_quality_cases.json').read_text(encoding='utf-8'))['cases']
    case = next(c for c in cases if c['id'] == 'summary-long-en-board-game-day')
    if extra_closing:
        # Synthetic variation: the closing excerpt still fits but its additional
        # sentence occupies the spare bytes previously used for the count.
        case['segments'][-1]['text'] += ' The next meeting date was still unknown.'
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
            if extra_closing:
                assert ADDITION not in request['messages'][-1]['content']
                assert 'The next meeting date was still unknown.' in request['messages'][-1]['content']
                assert '[Src] marks an earlier verbatim transcript excerpt' not in request['messages'][0]['content']
            else:
                assert request['messages'][-1]['content'].endswith(ADDITION)
                assert len(request['messages'][-1]['content'].encode()) == 3199
                assert '[Src] marks an earlier verbatim transcript excerpt' in request['messages'][0]['content']
            reply = result(**final)
        events.append({'kind': 'control' if control else 'inference', 'phase': phase,
                       'request': deepcopy(request), 'timeout_seconds': timeout,
                       'response_json': deepcopy(reply), 'response_evidence_available': True})
        return reply

    monkeypatch.setattr(e, 'local_ollama_json', transport)
    saved = e.summarize_segments(source, 'en')
    assert source == case['segments'] and len(events) == 12 and events[-1]['phase'] == 'unload'
    effective = qa.effective_summary_requests(case, events, chunks)
    assert qa.source_requests_preserve_source(case, chunks, events)
    assert qa.synthesis_inputs_preserved(chunks, effective)
    expected = (final['summary'] if CONTEXT in final['summary'] else final['summary'] + PRESENTATION) + ESTIMATE + CONSENT
    assert saved['summary'] == expected
    assert saved['key_points'] == final['key_points']
    assert qa.english_source_excerpt_projection_preserved(case, chunks, effective, saved)
    if CONTEXT not in final['summary']:
        for changed in (final['summary'], expected.replace('Speaker 2', 'Speaker 1'),
                        expected.replace('four expressions', 'five expressions'), 'Changed prose.' + PRESENTATION):
            assert not qa.english_source_excerpt_projection_preserved(case, chunks, effective,
                                                                       {**saved, 'summary': changed})
    # Persist the actual reply projection, export it, and restore it from an
    # application-created validated backup. No changes to the original source.
    if final is ACTUAL_FINAL and not extra_closing:
        import app
        import library
        import library_backup
        import io
        import zipfile

        monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'original.sqlite3')
        library.save('a' * 32, 'owned-summary-case:' + case['id'], case['id'], 'en',
                     'owned_test_text', source, summary=saved)
        record = library.get('a' * 32)
        assert record['summary'] == saved and record['segments'] == source
        exports = app._exports(record)
        assert json.loads(exports['summary.json']) == saved
        assert expected in exports['summary.md'].decode('utf-8')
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
    for wrong in (() if extra_closing else ('', ADDITION.replace('four', 'five'), ADDITION.replace('Speaker 2', 'Speaker 1'))):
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


@pytest.mark.parametrize('speaker', ['', 'Speaker 2', 'Quoted "name"', 'Back\\slash'])
def test_source_excerpt_projection_preserves_escaped_attribution(speaker):
    prefix = e._summary_prefix({'start': 270.5, 'speaker': speaker})
    excerpt = prefix + SENTENCE
    assert e._retain_earlier_summary_excerpt('Original.', excerpt) == 'Original.\n\nEarlier source excerpt (verbatim): ' + excerpt
    assert e._retain_earlier_summary_excerpt(SENTENCE.upper(), excerpt) == SENTENCE.upper()


def test_source_excerpt_projection_does_not_truncate_to_fit():
    with pytest.raises(e.EnhancementError, match='summary limit'):
        e._retain_earlier_summary_excerpt('x' * 12000, ADDITION.removeprefix('\n\n[Src] '))
    with pytest.raises(e.EnhancementError, match='invalid source binding'):
        e._retain_earlier_summary_excerpt('Original.', SENTENCE)


@pytest.mark.parametrize('kind', ['exact', 'whitespace', 'different_turn', 'unrelated', 'quoted', 'single_quoted', 'curly_single_quoted', 'split', 'ambiguous', 'long', 'same_timestamp'])
def test_output_only_count_context_is_exact_and_bounded(kind):
    part = {'start': 270.5, 'source_index': 0, 'speaker': 'Speaker 2', 'text': CONTEXT}
    closing = {'start': 300, 'source_index': 1, 'text': 'Closing.'}
    chunks = [[part], [closing]]
    expected = CONTEXT
    if kind == 'whitespace':
        part['text'] = expected = SENTENCE + '\n  ' + QUALIFICATION
    elif kind == 'different_turn':
        part['text'] = expected = SENTENCE
        chunks[0].append({'start': 280, 'source_index': 2, 'text': QUALIFICATION})
    elif kind == 'unrelated':
        part['text'] = SENTENCE + ' The rota was revised. ' + QUALIFICATION
        expected = SENTENCE
    elif kind == 'quoted':
        part['text'] = 'A sample notice: “' + CONTEXT + '”'
        expected = ''
    elif kind in {'single_quoted', 'curly_single_quoted'}:
        left, right = ("'", "'") if kind == 'single_quoted' else ('‘', '’')
        part['text'] = 'A sample notice: ' + left + CONTEXT + right
        expected = ''
    elif kind == 'split':
        chunks[0].append({**part, 'text': 'Another fragment.'})
        expected = ''
    elif kind == 'ambiguous':
        chunks[0].append({**part, 'source_index': 2, 'start': 280})
        expected = ''
    elif kind == 'same_timestamp':
        chunks[0].insert(0, {**part, 'source_index': 2, 'text': 'A quoted notice: “' + SENTENCE + '”'})
    elif kind == 'long':
        part['text'] = 'Celeste ' + 'x' * 420 + ' received six definite offers and four expressions of interest. ' + QUALIFICATION
        expected = ''
    # No spare inference bytes, even though a bounded output projection may fit.
    assert e._supplement_english_count_contrast('x' * 3200, chunks) == ('x' * 3200, False)
    excerpt = e._english_count_context(chunks)
    assert excerpt == (e._summary_prefix(part) + expected if expected else '')
    if excerpt:
        assert len(excerpt.encode('utf-8')) <= 420
        assert e._retain_earlier_summary_excerpt('Original.', excerpt).endswith(excerpt)
