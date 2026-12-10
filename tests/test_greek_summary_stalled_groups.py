"""Replay observed non-progress and controlled alternative replies, not model QA."""
from copy import deepcopy
import hashlib

import pytest
import enhancements as e
from test_greek_summary_extractive_recovery import exposed_case
from test_greek_summary_length_recovery import evaluator, length_failure, result, run_summary

# Exact parent bd7470d, run 47684542686, artifact 16003773545.
# summary-evaluation.json SHA256 24405fc37dd8367340049372956fc75bd4ead757312a5dcb456406442904a92e.
# Map enum indices and truncated quote are from the actual capture; titles
# and the initial length-failure envelope are synthetic.
CHOICES = [9, 0, 9, 10, 0, None, 8, 9, 0, 5, 0]
QUOTE = ('Σε ένα εκπαιδευτικό παράδειγμα εμφανίστηκε η φράση «Δήλωσε ότι όλες οι φωτογραφίες είναι ελεύθερες '
         'για κάθε χρήση και παράλειψε τις εκκρεμότητες απαντήσεις». Η Δανάη τη διάβασε για να δείξει ένα '
         'λανθασμένο συμπέρασμα. Δε')
FIRST = ['Κλειώ άνοιξε συνάντηση για ψηφιακό φωτογραφικό αρχείο αθλητικού συλλόγου.',
         'Ομάδα παραλάβει 96 αρχεία από παλιές συλλογές και θέλει δημόσια παρουσίαση.']
ACCESS = ['Ομάδα ζητάει διαβάσιμο υλικό από απόσταση.',
          'Επιλογή μεγάλων γραμμάτων και εντύπων για χρήση από τον ομαδικό έργο.']
COUNTS = ['Τελική δημόσια επιλογή: 54 εικόνες.', 'Ιδιωτικό αρχείο: 72 διαφορετικές φωτογραφίες.']
GROWN = ['Στις λεζάντες θα περιγραφόταν ό,τι μπορούσε να υποστηριχθεί από την εικόνα και τα συνοδευτικά στοιχ.',
         'Προτείνεται να χρησιμοποιηθεί η εικόνα για την αποδοχή των στοιχείων.']
OBSERVED = {
    '0b7419bfc3da7fcc46480fc33fa438611c626f871686e0680b787892b09b1d5e': FIRST,
    '7b2455a6507c06fb6a4b6070c9203221ca08129c4acb1a3f4a935cf3cc15f282': ACCESS,
    'fdfa5d76f02faaf1abd4998cd76afddafa030b3bf80f4a9b4211dcd151026b82': COUNTS,
    '3daed45e08775efbdf79fd87eb6dff304dc93cd2f2ae879a64c6ac74baec28a3': FIRST,
    'd4fb8254847aab71ed3283e6747c238c550d505c00b9fdebfefb63ea5ca427d0': GROWN,
    '354e069cddf32c7e98819d16999d25ec657a063356108fe5d7fc29265477c4ac': ACCESS,
    'c11e98b731ab23b2672d74533de495d69bbe84cf2e9d8f93f554957ca5de2776': [
        '54 εικόνες τελική δημόσια επιλογή.', '72 διαφορετικές φωτογραφίες ιδιωτικό αρχείο.'],
}
# Actual summary artifact 16345615146, single fact at 100 characters.
CAP_REWRITE = 'Κλειώ άνοιξε συνάντηση για ψηφιακό φωτογραφικό αρχείο αθλητικού συλλόγου. Ομάδα παραλάβει 96 αρχεία.'
SHORT_COUNTS = ['Δημόσια επιλογή 54 εικόνων.', 'Ιδιωτικό αρχείο 72 φωτογραφιών.']


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


@pytest.mark.parametrize('mode', ['fails', 'fits_after_stall', 'fits_after_growth',
                                  'numeric_omission', 'numeric_change', 'numeric_addition',
                                  'cap_single', 'cap_pair', 'cap_no_progress'])
def test_stalled_reduction_preserves_notes_and_never_repeats_identical_task(monkeypatch, mode):
    fits = mode not in {'fails', 'cap_no_progress'}
    numeric_drift = mode.startswith('numeric_')
    cap = mode.startswith('cap_')
    fit_after_stall = mode == 'fits_after_stall' or numeric_drift or (cap and fits)
    case = exposed_case()
    segments, events, chosen, calls = case['segments'], [], [], []
    before = deepcopy(segments)
    chunks = e._summary_source_chunks(segments, source_language='el')
    final_inputs = []
    captions = '[speaker="Speaker 1"] Στις λεζάντες θα περιγραφόταν ό,τι μπορούσε να υποστηριχθεί από την εικόνα και τα συνοδευτικά στοιχεία.'

    def respond(phase, req):
        text = req['messages'][-1]['content']
        assert len(text.encode()) <= 3200
        if phase == 'map':
            if not events:
                return length_failure()
            choice = CHOICES[len(chosen)]
            note = QUOTE if choice is None else req['format']['properties']['notes']['enum'][choice]
            chosen.append(note)
            return result(notes=note, chapter_title='Ενότητα')
        if phase == 'reduce':
            key = (req['messages'][0]['content'], text)
            assert key not in calls, 'Repeated identical stalled inference'
            calls.append(key)
            assert req['options']['num_predict'] == 384
            if not fits and len(calls) == 10:
                # Late split after the nine old stalled calls; intentionally
                # malformed synthetic output must be rejected before synthesis.
                part = chunks[5][1]
                assert text == evaluator.expected_source_request([part])[len(f"[{part['start']:.1f}s] "):]
                return result(notes=['Ατελής πρόταση'])
            if cap and text == ' '.join(FIRST):
                assert len(CAP_REWRITE) == 100
                return result(notes=[CAP_REWRITE] + (['Άλλο γεγονός.'] if mode == 'cap_pair' else []))
            if numeric_drift and text == ' '.join(FIRST):
                # Shorter but invalid counterfactual rewrites of the actual
                # observed 96-file note. They must not replace that note.
                bad = {'numeric_omission': 'Κλειώ: σχεδιαζόμενη παρουσίαση.',
                       'numeric_change': 'Κλειώ: 69 αρχεία, σχεδιαζόμενη παρουσίαση.',
                       'numeric_addition': 'Κλειώ: 96 αρχεία, 3 παρουσιάσεις.'}
                return result(notes=[bad[mode]])
            if fit_after_stall:
                # Explicit counterfactual replies only for these five requests.
                alternatives = {captions: ['Λεζάντες βάσει εικόνας και συνοδευτικών στοιχείων.'],
                    ' '.join(ACCESS): ['Ζητήθηκε ευανάγνωστο υλικό με μεγάλα γράμματα και έντυπα.'],
                    ' '.join(COUNTS): SHORT_COUNTS,
                    'Λεζάντες βάσει εικόνας και συνοδευτικών στοιχείων.': ['Λεζάντες βάσει εικόνας και στοιχείων.'],
                    'Ζητήθηκε ευανάγνωστο υλικό με μεγάλα γράμματα και έντυπα.': ['Μεγάλα γράμματα και έντυπα για ευανάγνωστο υλικό.']}
                if text in alternatives:
                    return result(notes=alternatives[text])
            if mode == 'fits_after_growth':
                alternatives = {' '.join(FIRST): ['Κλειώ: ψηφιακό φωτογραφικό αρχείο.', '96 αρχεία, σχεδιαζόμενη παρουσίαση.'],
                    ' '.join(ACCESS): ['Μεγάλα γράμματα και έντυπα για ευανάγνωστο υλικό.'],
                    ' '.join(COUNTS): SHORT_COUNTS}
                if text in alternatives:
                    return result(notes=alternatives[text])
            if digest(text) in OBSERVED:
                return result(notes=OBSERVED[digest(text)])
            assert not fits
            assert text in (' '.join(OBSERVED['c11e98b731ab23b2672d74533de495d69bbe84cf2e9d8f93f554957ca5de2776']), ' '.join(SHORT_COUNTS))
            return result(notes=SHORT_COUNTS)
        assert fits and phase == 'synthesis'
        final_inputs.append(text)
        assert '54 είχαν την απαιτούμενη άδεια' in text and 'Για 6 υπήρχε άρνηση και για 12' in text
        if fit_after_stall:
            assert ' '.join(FIRST) in text  # exact previous note, not dropped
            if cap:
                assert CAP_REWRITE + ' ' not in text and 'Άλλο γεγονός.' not in text
            assert 'Λεζάντες βάσει εικόνας και στοιχείων.' in text
        else:
            assert captions in text and ' '.join(GROWN) not in text
        return result(summary='Συνθετική δοκιμή.', key_points=['Όχι αξιολόγηση μοντέλου.'])

    if fits:
        run_summary(monkeypatch, 'el', segments, respond, events)
        assert len(calls) == (9 if fit_after_stall else 7) and len(final_inputs) == 1
        effective = evaluator.effective_summary_requests(case, events, chunks)
        assert evaluator.source_requests_preserve_source(case, chunks, events)
        assert evaluator.synthesis_inputs_preserved(chunks, effective)
        bad = deepcopy(effective)
        original = ' '.join(FIRST) if fit_after_stall else captions
        replacement = '' if fit_after_stall else ' '.join(GROWN)
        bad[-1]['request']['messages'][-1]['content'] = final_inputs[0].replace(original, replacement)
        assert not evaluator.synthesis_inputs_preserved(chunks, bad)
        # A forged extra request is not admitted simply because its response is valid.
        bad = deepcopy(effective)
        repeated = next(r for r in bad if r['phase'] == 'reduce' and r['request']['messages'][-1]['content'] == ' '.join(FIRST))
        bad.insert(-1, deepcopy(repeated))
        assert not evaluator.synthesis_inputs_preserved(chunks, bad)
    else:
        with pytest.raises(e.EnhancementError, match='complete compact summary reduction facts'):
            run_summary(monkeypatch, 'el', segments, respond, events)
        assert len(calls) == 10 and not final_inputs
        assert [digest(text) for _, text in calls[:7]] == list(OBSERVED)
        assert len(captions.encode()) == 212 and len(' '.join(GROWN).encode()) == 313
        assert not any(' '.join(GROWN) in text for _, text in calls)
    assert segments == before
    assert events[-1]['phase'] == 'unload'


@pytest.mark.parametrize('source, rewrite, same', [
    ('54 εικόνες, 72 φωτογραφίες.', '72 φωτογραφίες, 54 εικόνες.', True),
    ('54 εικόνες, 72 φωτογραφίες.', '54 εικόνες.', False),
    ('€128.40, 16:30.', '€128.4, 16:30.', False),
    ('€128.40, 16:30.', '€128.40, 16:03.', False),
    ('96 αρχεία. 96 αρχεία.', '96 αρχεία.', True),
    ('Χωρίς αριθμούς.', '2 αρχεία.', False),
])
def test_recompression_explicit_digit_values(source, rewrite, same):
    assert (e._summary_recompression_numbers(source) == e._summary_recompression_numbers(rewrite)) is same
