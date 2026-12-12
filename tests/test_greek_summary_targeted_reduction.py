"""Replay actual compact map choices and reducer failure, not fresh inference."""
from copy import deepcopy
import hashlib

from test_greek_summary_extractive_recovery import exposed_case, historical_reducer_case
from test_greek_summary_length_recovery import evaluator, length_failure, result, run_summary
from test_greek_summary_quote_truncation import OBSERVED_NOTE, OBSERVED_TITLE
import enhancements as e

# Exact parent e9d6aff, independent QA 46984751482, artifact 15664068677.
# Map choices are the observed enum indices, including the non-enum quote.
CHOICES = [0, 0, 9, 0, 0, None, 8, 9, 0, 5, 0]
FIRST_REDUCTION = ('Η Κλειώ άνοιξε τη συνάντηση για το ψηφιακό φωτογραφικό αρχείο του αθλητικού συλλόγου. '
                   'Η Δανάη συγκέντρωσε άδειες χρήσης και στοιχεία επικοινωνίας. '
                   'Μερικές εικόνες δεν είχαν ασφαλή χρονολογία. Εγκρίθηκε ανώτατο όριο €215.')
FIRST_REDUCTION_FACTS = ["Η Δανάη συγκέντρωνε άδειες χρήσης και στοιχεία επικοινωνίας.", "Εγκρίθηκε ανώτατο όριο €215."]
FAILED_REDUCTION = ('Στις 540.5s, η ομάδα ζήτησε να διαβάσουν επισκέπτες το υλικό χωρίς να πλησιάζουν υπερβολικά '
                    'την οθόνη, προτείνοντας μεγαλύτερα γράμματα και έντυπα. Στις 630.5s, δύο εθελοντές '
                    'επιβεβαιώθηκαν για βοήθεια, ενώ τρεις άλλοι έ')
FIRST_INPUT = '842b9c4aa689f5f6896fcf9d65acd9ac60a4d0c62836866c1d352804ae2014b3'
FAILED_INPUT = 'd9f6f6496ba9315d8c0f60ade83ffdbf937aee895c970c396d25174563dfcde6'
# Actual b4783de, QA 47003059670, artifact 15670914394. The targeted
# 909-byte input still failed at the cap; timestamps were copied as events.
LATEST_FAILED_INPUT = '05b3e4bb301af3c4aab45b594368b42e46a1535aa3241e030cdf63fc31da61bb'
LATEST_FAILED_REDUCTION = ('Στις 540.5s, η ομάδα ζήτησε ότι οι επισκέπτες μπορούν να διαβάζουν χωρίς να πλησιάζουν '
                           'υπερβολικά την οθόνη, προτείνοντας μεγαλύτερα γράμματα και έντυπα. Στις 630.5s, '
                           'δύο εθελοντές επιβεβαιώθηκαν ότι μπορούν να βοηθήσουν')


def test_actual_reduction_failure_preserves_final_decisions(monkeypatch):
    case = historical_reducer_case()
    segments, events, selected, reductions = case['segments'], [], [], []
    original = deepcopy(segments)
    chunks = e._summary_source_chunks(segments, source_language='el')
    quote = e._summary_excerpt(chunks[5])

    def respond(phase, request):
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
            reductions.append(user)
            # Reconstruct the historical first request exactly; the new
            # reducer must receive the same speech and labels, sans offsets.
            if len(reductions) == 1:
                assert hashlib.sha256('\n\n'.join(selected[:5]).encode()).hexdigest() == FIRST_INPUT
                assert user == '\n\n'.join(note.split('] ', 1)[1] for note in selected[:5])
                # Synthetic structured reply, not actual inference.
                return result(notes=FIRST_REDUCTION_FACTS)
            assert hashlib.sha256('\n\n'.join(selected[6:8] + selected[8:9]).encode()).hexdigest() == LATEST_FAILED_INPUT
            assert user == '\n\n'.join(note.split('] ', 1)[1] for note in selected[6:7])
            system = request['messages'][0]['content']
            assert 'δεν είναι χρόνοι συμβάντων' in system
            assert 'Κράτησε πραγματικές ημερομηνίες, ώρες και αποδόσεις λόγου' in system
            # Synthetic reply only to the new, smaller request.
            return result(notes=['Ζητήθηκαν μεγαλύτερα γράμματα και έντυπα για καθιστή χρήση.'])
        assert phase == 'synthesis'
        expected = [' '.join(FIRST_REDUCTION_FACTS), quote,
            'Ζητήθηκαν μεγαλύτερα γράμματα και έντυπα για καθιστή χρήση.',
            *(note.split('] ', 1)[1] for note in selected[7:])]
        # Preserve every existing note. The spare bytes now carry one exact
        # later qualification from the same source segment.
        expected[-2] += '\n[Source qualification] Το όριο των €215 παρέμενε ίδιο και καμία πληρωμή δεν είχε αναφερθεί.'
        assert user == '\n\n'.join(expected)
        return result(summary='Συνθετική δοκιμή.', key_points=['Όχι αξιολόγηση μοντέλου.'])

    summary = run_summary(monkeypatch, 'el', segments, respond, events)
    assert [len(text.encode()) for text in reductions] == [1105, 367]
    assert segments == original
    assert [chapter['start'] for chapter in summary['chapters']] == [group[0]['start'] for group in chunks]
    assert evaluator.source_requests_preserve_source(case, chunks, events)
    effective = evaluator.effective_summary_requests(case, events, chunks)
    assert evaluator.synthesis_inputs_preserved(chunks, effective)
    for suffix in selected[7:]:
        changed = deepcopy(effective)
        changed[-1]['request']['messages'][-1]['content'] = changed[-1]['request']['messages'][-1]['content'].replace(suffix.split('] ', 1)[1], '')
        assert not evaluator.synthesis_inputs_preserved(chunks, changed)
    assert all(len(event['request']['messages'][-1]['content'].encode()) <= 3200
               for event in events if event['kind'] == 'inference')


def test_prefix_counts_exact_utf8_and_separators():
    group = ['α' * 100, 'β' * 100, '🙂' * 50, 'last']
    assert e._compact_reduction_prefix(group, 102) == 2  # 402 bytes
    assert e._compact_reduction_prefix(group, 103) == 3
    assert e._compact_reduction_prefix(group, 304) == 3  # 604 bytes
    assert e._compact_reduction_prefix(group, 305) == 4
    assert e._compact_reduction_prefix(group, 1000) == 4
    assert e._compact_reduction_prefix(['small'], 1) == 1
