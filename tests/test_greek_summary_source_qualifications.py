"""Bounded source supplementation; no new model inference is simulated as evidence."""
from copy import deepcopy
import hashlib

import pytest
import enhancements as e
from test_greek_summary_extractive_recovery import exposed_case, historical_reducer_case
from test_greek_summary_length_recovery import evaluator, length_failure, result, run_summary
from test_greek_summary_quote_truncation import OBSERVED_NOTE, OBSERVED_TITLE

LABEL = '\n[Source qualification] '
QUALIFICATION = 'Η κράτηση του χώρου δεν σήμαινε ότι είχε ήδη γίνει η παρουσίαση ή ότι είχαν επιβεβαιωθεί οι τρεις επιπλέον εθελοντές.'
# Actual 6c3e4ba, summary artifact 15896956377. The 2958-byte synthesis
# input lacked the qualification; model incorrectly implied a completed event.
FINAL_INPUT = '613f2b49468e1fdedf4fcefcbe871df3100ecd29ef4b9ad6af4b149a96902b9c'
CHOICES = [0, 0, 9, 0, 0, None, 8, 9, 0, 5, 0]
REDUCTIONS = [
    ('e605f4336c4e8c7e9ff8c4fdddbcec7ce0e9f9e880ba43fc2f80be829a1d8e4f',
     ['Κλειώ άνοιξε συνάντηση για ψηφιακό φωτογραφικό αρχείο αθλητικού συλλόγου.',
      'Δανάη συγκέντρωσε άδειες χρήσης και στοιχεία επικοινωνίας προσώπων που απαντήσουν.']),
    ('a0422530724fc758ba78567d46aa96e21a2605cddf0d73627dcd25acffb76934',
     ['Ομάδα ζητάει επισκέπτες να διαβάζουν υλικό χωρίς πλησιάζειν υπερβολικά την οθόνη.',
      'Συζήτησε μεγαλύτερα γράμματα και έντυπα για χρήση στην υποδοχή.']),
]


def test_observed_late_qualification_reaches_synthesis_without_losing_notes(monkeypatch):
    case = historical_reducer_case()
    segments, events, selected = case['segments'], [], []
    original = deepcopy(segments)
    reduction_index = 0

    def respond(phase, request):
        nonlocal reduction_index
        user = request['messages'][-1]['content']
        if phase == 'map':
            if not events:
                return length_failure()
            choice = CHOICES[len(selected)]
            note = (OBSERVED_NOTE if choice is None else
                    request['format']['properties']['notes']['enum'][choice])
            selected.append(note)
            return result(notes=note, chapter_title=OBSERVED_TITLE if choice is None else 'Ενότητα')
        if phase == 'reduce':
            expected, facts = REDUCTIONS[reduction_index]
            reduction_index += 1
            assert hashlib.sha256(user.encode()).hexdigest() == expected
            # The exact observed ba4c324 reducer inputs included the funding
            # limit and the distinct confirmed/interested volunteer counts.
            # Keep those inputs and the same budget, but prioritize numerical
            # distinctions and avoid spending both output items on one topic.
            system = request['messages'][0]['content']
            assert 'Πρώτα τελικές αποφάσεις, όρια και αριθμητικές διακρίσεις' in system
            assert 'Διαφορετικά γεγονότα ανά πρόταση' in system
            assert 'Κράτησε αριθμό, μονάδα, αντικείμενο' in system
            assert 'Ξεχώρισε επιβεβαιωμένα, εκκρεμή' in system
            assert request['options']['num_predict'] == 384
            return result(notes=facts)
        assert phase == 'synthesis'
        assert user.count(LABEL) == 1 and LABEL + QUALIFICATION in user
        parent = user.replace(LABEL + QUALIFICATION, '')
        assert hashlib.sha256(parent.encode()).hexdigest() == FINAL_INPUT
        assert len(parent.encode()) == 2958 and len(user.encode()) <= 3200
        assert QUALIFICATION in segments[-2]['text']
        # Counterfactual final reply, not the actual model's answer.
        return result(summary='Η παρουσίαση εκκρεμεί.', key_points=['Η αίθουσα επιβεβαιώθηκε.'])

    answer = run_summary(monkeypatch, 'el', segments, respond, events)
    chunks = e._summary_source_chunks(segments, source_language='el')
    assert segments == original and reduction_index == 2
    assert [c['start'] for c in answer['chapters']] == [g[0]['start'] for g in chunks]
    assert sum(x['kind'] == 'inference' for x in events) == 15
    effective = evaluator.effective_summary_requests(case, events, chunks)
    assert evaluator.source_requests_preserve_source(case, chunks, events)
    assert evaluator.synthesis_inputs_preserved(chunks, effective)
    assert evaluator.greek_closing_source_projection_preserved(case, chunks, effective, answer)
    duplicate_context = ('\n\nΠρογενέστερο απόσπασμα πηγής (αυτούσιο, όχι περίληψη):\n'
                         '[45.5s] [speaker="Speaker 1"] Βρήκε 24 επιπλέον αντίγραφα εικόνων '
                         'που υπήρχαν ήδη στη συλλογή, οπότε οι διαφορετικές φωτογραφίες ήταν 72.')
    assert answer['summary'].endswith(segments[-2]['text'] + duplicate_context)
    for changed in (answer['summary'].replace(QUALIFICATION, 'Η παρουσίαση έγινε.'),
                    answer['summary'].replace('[810.5s]', '[811.5s]')):
        assert changed != answer['summary']
        assert not evaluator.greek_closing_source_projection_preserved(
            case, chunks, effective, {**answer, 'summary': changed})
    for wrong in ('', LABEL + 'Η παρουσίαση έγινε.', LABEL + QUALIFICATION[:-1]):
        changed = deepcopy(effective)
        final = changed[-1]['request']['messages'][-1]
        final['content'] = final['content'].replace(LABEL + QUALIFICATION, wrong)
        assert not evaluator.synthesis_inputs_preserved(chunks, changed)


@pytest.mark.parametrize('budget_delta,added', [(0, True), (-1, False), (10, True)])
def test_exact_utf8_bound_and_same_speaker_note(monkeypatch, budget_delta, added):
    excerpt = 'Η αίθουσα κρατήθηκε.'
    note = '[speaker="Reader"] ' + excerpt
    negative = 'Η παρουσίαση δεν έχει γίνει.'
    original = excerpt + ' Προηγήθηκε συζήτηση. ' + negative
    notes = ['Άλλα στοιχεία.', note, 'Τέλος.']
    joined = '\n\n'.join(notes)
    expected = joined.replace(note, note + LABEL + negative)
    monkeypatch.setattr(e, 'MAX_SUMMARY_INPUT_BYTES', len(expected.encode()) + budget_delta)
    assert e._supplement_compact_qualification(notes, [(note, excerpt, original)]) == (expected if added else joined)
    assert notes == ['Άλλα στοιχεία.', note, 'Τέλος.']


@pytest.mark.parametrize('notes,selections', [
    (['Άλλο.'], [('Αρχή.', 'Αρχή.', 'Αρχή. Η αίθουσα δεν εγκρίθηκε.')]),
    (['Αρχή.', 'Αρχή.'], [('Αρχή.', 'Αρχή.', 'Αρχή. Η αίθουσα δεν εγκρίθηκε.')]),
    (['Αρχή.'], [('Αρχή.', 'Αρχή.', 'Αρχή. Η αίθουσα δεν εγκρίθηκε.')] * 2),
    (['Αρχή.'], [('Αρχή.', 'Αρχή.', 'Αρχή. Αρχή. Η αίθουσα δεν εγκρίθηκε.')]),
    (['Αρχή.'], [('Αρχή.', 'Αρχή.', 'Αρχή. «Η αίθουσα δεν εγκρίθηκε.»')]),
    (['Αρχή.'], [('Αρχή.', 'Αρχή.', 'Αρχή. Η αίθουσα δεν εγκρίθηκε;')]),
    (['Αρχή.'], [('Αρχή.', 'Αρχή.', 'Αρχή. Η αίθουσα δεν εγκρίθηκε')]),
    (['Αρχή.'], [('Αρχή.', 'Αρχή.', 'Αρχή. Η αίθουσα εγκρίθηκε.')]),
    (['Αρχή.', 'Η αίθουσα δεν εγκρίθηκε.'], [('Αρχή.', 'Αρχή.', 'Αρχή. Η αίθουσα δεν εγκρίθηκε.')]),
])
def test_ambiguous_missing_quoted_or_incomplete_context_is_not_added(notes, selections):
    assert e._supplement_compact_qualification(notes, selections) == '\n\n'.join(notes)
