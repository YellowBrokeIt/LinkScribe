"""Replay the observed compact Greek quote-note failure; no model-quality claim."""
from copy import deepcopy
import hashlib

import pytest
import enhancements as e
from test_greek_summary_extractive_recovery import exposed_case
from test_greek_summary_length_recovery import evaluator, length_failure, result, run_summary, source


# Actual 9caf35d / artifact 15598387290, seventh inference in the long Greek case.
# The service returned a successful JSON stop at 220 characters, ending midword.
OBSERVED_NOTE = ('Σε ένα εκπαιδευτικό παράδειγμα εμφανίστηκε η φράση «Δήλωσε ότι όλες οι φωτογραφίες '
                 'είναι ελεύθερες για κάθε χρήση και παράλειψε τις εκκρεμότητες απαντήσεις». '
                 'Η Δανάη τη διάβασε για να δείξει ένα λανθασμένο συμπέρασμα. Δε')
OBSERVED_TITLE = 'Επαναφορά κριτικής στο παράδειγμα'


def test_truncated_quoted_map_retains_full_original_context(monkeypatch):
    case = exposed_case()
    segments, events = case['segments'], []
    original = deepcopy(segments)
    chunks = e._summary_source_chunks(segments, source_language='el')
    quote = e._summary_excerpt(chunks[5])
    assert len(OBSERVED_NOTE) == 220 and len(quote.encode()) == 1599
    assert 'δεν περιέγραφε πραγματική απόφαση' in quote
    assert hashlib.sha256(quote.encode()).hexdigest() == 'c617d98bd3d326fb00376a01dd41e827f793213ef0fc586dcdc8eba2e6149f1b'
    forwarded = []

    def respond(phase, request):
        user = request['messages'][-1]['content']
        if phase == 'map':
            if not events:
                return length_failure()
            if user == quote:
                assert 'enum' not in request['format']['properties']['notes']
                return result(notes=OBSERVED_NOTE, chapter_title=OBSERVED_TITLE)
            choices = request['format']['properties']['notes']['enum']
            return result(notes=choices[0], chapter_title='Ενότητα')
        if quote in user:
            forwarded.append(user)
        assert OBSERVED_NOTE not in user
        if phase == 'reduce':
            assert 'παρατιθέμενου λάθους' in request['messages'][0]['content']
            return result(notes='Το παράδειγμα ήταν λανθασμένο, όχι απόφαση.' if quote in user else 'Άλλες σημειώσεις.')
        return result(summary='Συνθετική δοκιμή, όχι αξιολόγηση μοντέλου.', key_points=['Το παράδειγμα δεν ήταν απόφαση.'])

    summary = run_summary(monkeypatch, 'el', segments, respond, events)
    assert segments == original
    assert len(forwarded) == 1 and quote in forwarded[0]
    calls = [event for event in events if event['kind'] == 'inference']
    assert len([event for event in calls if event['phase'] == 'map']) == len(chunks) + 1
    assert len([event for event in calls if event['phase'] == 'map' and event['request']['messages'][-1]['content'] == quote]) == 1
    assert [chapter['start'] for chapter in summary['chapters']] == [group[0]['start'] for group in chunks]
    assert summary['chapters'][5]['title'] == OBSERVED_TITLE
    assert all(len(event['request']['messages'][-1]['content'].encode()) <= 3200 for event in calls)
    assert evaluator.source_requests_preserve_source(case, chunks, events)
    effective = evaluator.effective_summary_requests(case, events, chunks)
    assert evaluator.synthesis_inputs_preserved(chunks, effective)
    for replacement in (OBSERVED_NOTE, quote[:-1], quote.replace('Speaker 1', 'Speaker 2'), ''):
        tampered = deepcopy(effective)
        for event in tampered:
            if event['phase'] in {'reduce', 'synthesis'} and quote in event['request']['messages'][-1]['content']:
                event['request']['messages'][-1]['content'] = event['request']['messages'][-1]['content'].replace(quote, replacement)
                break
        assert not evaluator.synthesis_inputs_preserved(chunks, tampered)


@pytest.mark.parametrize('bad_note,bad_title', [(OBSERVED_NOTE + 'α', OBSERVED_TITLE),
    (OBSERVED_NOTE, 'α' * 61), ('-' * 220, OBSERVED_TITLE), ('α' * 219 + '\ud800', OBSERVED_TITLE)])
def test_invalid_compact_reply_does_not_use_quote_recovery(monkeypatch, bad_note, bad_title):
    events = []
    segments = [{'start': 0, 'text': '«Ανακριβής δήλωση». Δεν ήταν απόφαση.'},
                {'start': 10, 'text': 'β' * 1650}]
    def respond(phase, request):
        return length_failure() if not events else result(notes=bad_note, chapter_title=bad_title)
    with pytest.raises(e.EnhancementError):
        run_summary(monkeypatch, 'el', segments, respond, events)
    assert len([event for event in events if event['kind'] == 'inference']) == 2


@pytest.mark.parametrize('segments', [source(),
    [{'start': 0, 'text': '«' + 'α' * 900 + '».'}, {'start': 10, 'text': 'β' * 1000}],
    [{'start': 0, 'text': '«' + 'α' * 1700 + '».'}]])
def test_truncation_without_bounded_whole_quote_group_still_fails(monkeypatch, segments):
    events = []
    def respond(phase, request):
        return length_failure() if not events else result(notes='α' * 220, chapter_title='Ενότητα')
    with pytest.raises(e.EnhancementError, match='possibly truncated'):
        run_summary(monkeypatch, 'el', segments, respond, events)
    assert len([event for event in events if event['kind'] == 'inference']) == 2
