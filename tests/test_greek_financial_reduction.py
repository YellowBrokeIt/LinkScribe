"""Preserve a selected source financial contrast across compact reductions."""
from copy import deepcopy

import enhancements as e
import pytest
from test_greek_summary_extractive_recovery import exposed_case
from test_greek_summary_length_recovery import evaluator, length_failure, result, run_summary

# Actual 532975e, QA 47478080904, artifact 15916058059. The first
# reduction accepted both generated facts but dropped BOTH amounts.
CHOICES = [9, 0, 9, 10, 0, None, 8, 9, 0, 5, 0]
QUOTE_NOTE = ('Σε ένα εκπαιδευτικό παράδειγμα εμφανίστηκε η φράση «Δήλωσε ότι όλες οι φωτογραφίες είναι ελεύθερες για κάθε χρήση και παράλειψε τις εκκρεμότητες απαντήσεις». '
              'Η Δανάη τη διάβασε για να δείξει ένα λανθασμένο συμπέρασμα. Δε')
FINANCE = ('[speaker="Speaker 2"] Για τις εκτυπώσεις και τα απαραίτητα υλικά είχε εγκριθεί ανώτατο όριο €215. '
           'Η προσφορά των €128.40 ήταν μια αρχική εκτίμηση για συγκεκριμένες διαστάσεις και δεν είχε ακόμη γίνει δεκτή.')


def test_actual_map_financial_contrast_survives_reduction(monkeypatch):
    case = exposed_case()
    segments, events, selected, reductions = case['segments'], [], [], []
    original = deepcopy(segments)
    def respond(phase, request):
        user = request['messages'][-1]['content']
        if phase == 'map':
            if not events:
                return length_failure()
            choice = CHOICES[len(selected)]
            note = (QUOTE_NOTE if choice is None else request['format']['properties']['notes']['enum'][choice])
            selected.append(note)
            return result(notes=note, chapter_title='Ενότητα')
        if phase == 'reduce':
            reductions.append(user)
            assert FINANCE not in user
            # These are synthetic replies to the changed reduction inputs.
            if len(reductions) == 1:
                return result(notes=['Η ομάδα παρέλαβε 96 αρχεία.', 'Η Δανάη συγκέντρωνε τις άδειες χρήσης.'])
            return result(notes=['Οι λεζάντες θα στηρίζονταν στα διαθέσιμα στοιχεία.'])
        assert phase == 'synthesis'
        assert FINANCE in user
        assert len(user.encode()) <= 3200
        return result(summary='Η παρουσίαση εκκρεμεί.', key_points=['Το όριο ήταν €215.'])
    answer = run_summary(monkeypatch, 'el', segments, respond, events)
    assert segments == original
    chunks = e._summary_source_chunks(segments, source_language='el')
    assert [chapter['start'] for chapter in answer['chapters']] == [group[0]['start'] for group in chunks]
    assert evaluator.source_requests_preserve_source(case, chunks, events)
    effective = evaluator.effective_summary_requests(case, events, chunks)
    assert evaluator.synthesis_inputs_preserved(chunks, effective)
    for wrong in ('', FINANCE.replace('128.40', '128.41'), FINANCE.replace('δεν είχε', 'είχε')):
        bad = deepcopy(effective)
        final = bad[-1]['request']['messages'][-1]
        final['content'] = final['content'].replace(FINANCE, wrong)
        assert not evaluator.synthesis_inputs_preserved(chunks, bad)


@pytest.mark.parametrize('text,expected', [
    ('Το όριο ήταν €215. Η προσφορά €128.40 δεν εγκρίθηκε.', True),
    ('Το όριο ήταν €215. Η προσφορά € 215,00 δεν εγκρίθηκε.', False),
    ('Το όριο ήταν €215. Η προσφορά €128,40 εγκρίθηκε.', False),
    ('Το όριο ήταν €215 και 128 άτομα δεν ήρθαν.', False),
    ('Το όριο ήταν €215. Η προσφορά €128.40 δεν εγκρίθηκε', False),
    ('«Το όριο ήταν €215. Η προσφορά €128.40 δεν εγκρίθηκε.»', False),
])
def test_only_complete_explicit_qualified_contrasts(text, expected):
    assert e._qualified_financial_source_note(text, text) is expected
    assert not e._qualified_financial_source_note(text, text + ' ' + text)
