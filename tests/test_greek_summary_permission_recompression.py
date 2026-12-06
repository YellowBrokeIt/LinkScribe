"""Recorded map/reducer choices from 5b0a820; no fresh inference claim."""
from copy import deepcopy
import hashlib

import pytest
import enhancements as e
from test_greek_summary_extractive_recovery import exposed_case, historical_reducer_case
from test_greek_summary_length_recovery import evaluator, length_failure, result, run_summary

# Actual QA 47617903878, artifact 15974804115, summary-evaluation.json
# SHA256 f891abc00921276492d5e7d7363df847ff47b4b1a3b8e538166ef159b72a19af.
CHOICES = [9, 0, 9, 10, 0, None, 8, 9, 0, 5, 0]
QUOTE = ('Σε ένα εκπαιδευτικό παράδειγμα εμφανίστηκε η φράση «Δήλωσε ότι όλες οι φωτογραφίες είναι ελεύθερες '
         'για κάθε χρήση και παράλειψε τις εκκρεμότητες απαντήσεις». Η Δανάη τη διάβασε για να δείξει ένα '
         'λανθασμένο συμπέρασμα. Δε')
CONTRAST = ('Από τις 72 διαφορετικές φωτογραφίες, 54 είχαν την απαιτούμενη άδεια για τη συγκεκριμένη δημόσια παρουσίαση. '
            'Για 6 υπήρχε άρνηση και για 12 δεν είχε ακόμη δοθεί απάντηση.')
REDUCTIONS = [
    ('0b7419bfc3da7fcc46480fc33fa438611c626f871686e0680b787892b09b1d5e',
     ['Κλειώ άνοιξε συνάντηση για ψηφιακό φωτογραφικό αρχείο αθλητικού συλλόγου.',
      'Ομάδα παραλάβει 96 αρχεία από παλιές συλλογές και θέλει δημόσια παρουσίαση.']),
    ('7b2455a6507c06fb6a4b6070c9203221ca08129c4acb1a3f4a935cf3cc15f282',
     ['Ομάδα ζητάει διαβάσιμο υλικό από απόσταση χωρίς υπερβολική προσέγγιση στην οθόνη.',
      'Επιλογή μεγαλύτερων γραμμάτων και εντύπων για βελτίωση διαβασίμου υλικού από την ομάδα.']),
    ('fdfa5d76f02faaf1abd4998cd76afddafa030b3bf80f4a9b4211dcd151026b82',
     ['Τελική δημόσια επιλογή: 54 εικόνες.', 'Ιδιωτικό αρχείο: 72 διαφορετικές φωτογραφίες.']),
]


def test_permission_contrast_is_present_in_observed_enum_and_local_priority():
    case = exposed_case()
    chunks = e._summary_source_chunks(case['segments'], source_language='el')
    choices = [e._compact_map_choices(g, case['segments']) for g in chunks]
    guided = [i for i, options in enumerate(choices) if 'αριθμητική διάκριση' in e._greek_extractive_map_prompt(options)]
    assert guided == [8]
    assert choices[8][0].startswith('[720.5s]')  # actual model chose the generic introduction
    assert choices[8][10] == '[765.5s] [speaker="Speaker 1"] ' + CONTRAST
    assert e._permission_count_source_note(CONTRAST, case['segments'][-3]['text'])
    assert evaluator.expected_permission_count_contrast(CONTRAST)
    assert len(choices[8][10]) <= 220


@pytest.mark.parametrize('bad', [CONTRAST.replace('άρνηση', 'έγκριση'),
                                CONTRAST.replace('άδεια', 'εικόνα'),
                                CONTRAST.replace('δεν είχε ακόμη δοθεί απάντηση', 'δόθηκε απάντηση'),
                                CONTRAST.replace('72', '54').replace('6', '54').replace('12', '54'),
                                '«' + CONTRAST + '»', CONTRAST[:-1]])
def test_incomplete_or_unqualified_contrast_is_not_promoted(bad):
    assert not e._permission_count_source_note(bad, bad)
    assert not evaluator.expected_permission_count_contrast(bad)


def test_ambiguous_or_quoted_original_is_not_protected():
    assert not e._permission_count_source_note(CONTRAST, CONTRAST + ' ' + CONTRAST)
    assert not e._permission_count_source_note(CONTRAST, '«παράδειγμα» ' + CONTRAST)


@pytest.mark.parametrize('shorten', [False, True])
def test_recorded_stalled_reduction_gets_new_task_not_new_budget(monkeypatch, shorten):
    case = historical_reducer_case()
    segments, events, selected, reductions = case['segments'], [], [], []
    original = deepcopy(segments)

    def respond(phase, request):
        user = request['messages'][-1]['content']
        if phase == 'map':
            if not events:
                return length_failure()
            choice = CHOICES[len(selected)]
            note = QUOTE if choice is None else request['format']['properties']['notes']['enum'][choice]
            selected.append(note)
            return result(notes=note, chapter_title='Ενότητα')
        if phase == 'reduce':
            index = len(reductions)
            reductions.append(user)
            assert request['options']['num_predict'] == 384
            if index < 3:
                expected, facts = REDUCTIONS[index]
                assert hashlib.sha256(user.encode()).hexdigest() == expected
                assert request['messages'][0]['content'] == evaluator.expected_greek_reduction_prompt()
                return result(notes=facts)
            facts = REDUCTIONS[index - 3][1]
            assert user == ' '.join(facts)  # all three actual second-round responses copied this input
            assert request['messages'][0]['content'] == evaluator.expected_recompression_prompt(user)
            if shorten:
                assert index == 3
                # Controlled counterfactual, NOT an actual model response.
                return result(notes=['Η Κλειώ άνοιξε συνάντηση για το φωτογραφικό αρχείο.',
                                     'Η ομάδα παρέλαβε 96 αρχεία, σχεδίαζε παρουσίαση.'])
            return result(notes=facts)
        assert phase == 'synthesis' and len(user.encode()) <= 3200
        assert '54 εικόνες.' in user and '72 διαφορετικές φωτογραφίες.' in user
        return result(summary='Συνθετική δοκιμή.', key_points=['Όχι αξιολόγηση μοντέλου.'])

    if not shorten:
        with pytest.raises(e.EnhancementError, match='could not fit all transcript notes'):
            run_summary(monkeypatch, 'el', segments, respond, events)
        assert len(reductions) == 6  # same non-progress rejection; no retry loop
    else:
        run_summary(monkeypatch, 'el', segments, respond, events)
        assert len(reductions) == 4
        chunks = e._summary_source_chunks(segments, source_language='el')
        effective = evaluator.effective_summary_requests(case, events, chunks)
        assert evaluator.source_requests_preserve_source(case, chunks, events)
        assert evaluator.synthesis_inputs_preserved(chunks, effective)
        bad = deepcopy(effective)
        repeated = [r for r in bad if r['phase'] == 'reduce'][-1]
        repeated['request']['messages'][0]['content'] = evaluator.expected_greek_reduction_prompt()
        assert not evaluator.synthesis_inputs_preserved(chunks, bad)
    assert segments == original


def test_selected_permission_counts_survive_reduction_with_original_speaker(monkeypatch):
    case = exposed_case()
    segments, events, selected, reductions = case['segments'], [], [], []

    def respond(phase, request):
        user = request['messages'][-1]['content']
        if phase == 'map':
            if not events:
                return length_failure()
            index = len(selected)
            choice = 10 if index == 8 else CHOICES[index]
            note = QUOTE if choice is None else request['format']['properties']['notes']['enum'][choice]
            selected.append(note)
            return result(notes=note, chapter_title='Ενότητα')
        if phase == 'reduce':
            assert CONTRAST not in user
            reductions.append(user)
            return result(notes=['Σύντομη δοκιμαστική σημείωση.'])
        assert phase == 'synthesis'
        assert '[speaker="Speaker 1"] ' + CONTRAST in user
        assert len(user.encode()) <= 3200
        return result(summary='Συνθετική δοκιμή.', key_points=['Όχι αξιολόγηση μοντέλου.'])

    run_summary(monkeypatch, 'el', segments, respond, events)
    assert reductions
    chunks = e._summary_source_chunks(segments, source_language='el')
    effective = evaluator.effective_summary_requests(case, events, chunks)
    assert evaluator.source_requests_preserve_source(case, chunks, events)
    assert evaluator.synthesis_inputs_preserved(chunks, effective)
    bad = deepcopy(effective)
    final = bad[-1]['request']['messages'][-1]
    final['content'] = final['content'].replace(CONTRAST, '')
    assert not evaluator.synthesis_inputs_preserved(chunks, bad)
