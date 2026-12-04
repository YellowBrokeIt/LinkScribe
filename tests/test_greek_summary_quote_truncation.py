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
# Actual 226d40d / artifact 15658555905, first reduction. Valid JSON, stop,
# but all 220 characters consumed and the last conjunction is unfinished.
OBSERVED_REDUCTION = ('Η Κλειώ άνοιξε συνάντηση για ψηφιακό φωτογραφικό αρχείο αθλητικού συλλόγου. '
                      'Η Δανάη συγκέντρωσε άδειες χρήσης και στοιχεία επικοινωνίας. '
                      'Μερικές εικόνες δεν είχαν ασφαλή χρονολογία. Εγκριμένο όριο €215 για εκτυπώσεις και')


def test_truncated_quoted_map_retains_full_original_context(monkeypatch):
    case = exposed_case()
    segments, events = case['segments'], []
    original = deepcopy(segments)
    chunks = e._summary_source_chunks(segments, source_language='el')
    quote = e._summary_excerpt(chunks[5])
    assert len(OBSERVED_NOTE) == len(OBSERVED_REDUCTION) == 220 and len(quote.encode()) == 1599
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
            # The latest actual reducer also stopped at the character cap.
            if quote in user:
                return result(notes=OBSERVED_REDUCTION)
            return result(notes=['Άλλες σημειώσεις.'])
        return result(summary='Συνθετική δοκιμή, όχι αξιολόγηση μοντέλου.', key_points=['Το παράδειγμα δεν ήταν απόφαση.'])

    summary = run_summary(monkeypatch, 'el', segments, respond, events)
    assert segments == original
    assert len(forwarded) == 1 and quote in forwarded[0]
    assert all(quote not in event['request']['messages'][-1]['content']
               for event in events if event['phase'] == 'reduce')
    assert quote in next(event['request']['messages'][-1]['content']
                         for event in events if event['phase'] == 'synthesis')
    calls = [event for event in events if event['kind'] == 'inference']
    assert len([event for event in calls if event['phase'] == 'map']) == len(chunks) + 1
    assert len([event for event in calls if event['phase'] == 'map' and event['request']['messages'][-1]['content'] == quote]) == 1
    assert [chapter['start'] for chapter in summary['chapters']] == [group[0]['start'] for group in chunks]
    assert summary['chapters'][5]['title'] == OBSERVED_TITLE
    assert all(len(event['request']['messages'][-1]['content'].encode()) <= 3200 for event in calls)
    assert evaluator.source_requests_preserve_source(case, chunks, events)
    effective = evaluator.effective_summary_requests(case, events, chunks)
    assert evaluator.synthesis_inputs_preserved(chunks, effective)
    for replacement in (OBSERVED_NOTE, OBSERVED_REDUCTION, quote[:-1], quote.replace('Speaker 1', 'Speaker 2'), ''):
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


def test_reduction_groups_preserve_order_and_existing_byte_bound():
    first, second = '«α»' * 260, '«β»' * 280
    ordinary = ['γ' * 600, 'δ' * 600, 'ε' * 600, 'ζ' * 600]
    notes = [ordinary[0], ordinary[1], first, ordinary[2], second, ordinary[3]]
    grouped = list(e._summary_reduction_groups(notes, {first, second}))
    assert grouped == [(ordinary[:2], False), ([first], True),
                       ([ordinary[2]], False), ([second], True), ([ordinary[3]], False)]
    assert [note for group, _ in grouped for note in group] == notes
    assert all(len('\n\n'.join(group).encode()) <= 3200 for group, _ in grouped)
    assert list(e._summary_reduction_groups(notes, set())) == [(group, False) for group in e._summary_note_groups(notes)]


def test_recovered_context_that_cannot_fit_is_not_silently_discarded(monkeypatch):
    # Three individually eligible, whole quote-bearing chunks exceed the
    # synthesis budget together. No reduction of them can be justified.
    segments = [{'start': float(i * 10), 'text': f'«Λάθος {i}». Δεν ήταν απόφαση. ' + 'α' * 760}
                for i in range(3)]
    events = []
    def respond(phase, request):
        assert phase == 'map'
        return length_failure() if not events else result(notes=OBSERVED_NOTE, chapter_title='Ενότητα')
    with pytest.raises(e.EnhancementError, match='could not fit all transcript notes'):
        run_summary(monkeypatch, 'el', segments, respond, events)
    assert len([event for event in events if event['kind'] == 'inference']) == 4
