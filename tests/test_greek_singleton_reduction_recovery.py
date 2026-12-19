"""Replay rejected singleton compression; successful alternatives are synthetic."""
from copy import deepcopy

import enhancements as e
import pytest
from test_greek_summary_extractive_recovery import exposed_case
from test_greek_summary_length_recovery import evaluator, length_failure, result, run_summary
from test_greek_summary_omitted_permission import MAPS, REDUCERS, CONTRAST, digest
from test_greek_summary_quote_truncation import OBSERVED_NOTE

# Actual 5c2c8a7, QA 47667344834, artifact 15996506772.
# JSON SHA256 9a97e8dbb167cf2e001877db5037671a151301cc11e1176fd51aac5cf1da8152.
# The first 15 request hashes and responses match the preceding captured run.
CAPTION = '[speaker="Speaker 1"] Στις λεζάντες θα περιγραφόταν ό,τι μπορούσε να υποστηριχθεί από την εικόνα και τα συνοδευτικά στοιχεία.'
REJECTED = [
    'Στις λεζάντες θα περιγραφόταν ό,τι μπορούσε να υποστηριχθεί από την εικόνα και τα συνοδευτικά στοιχ.',
    'Προτείνεται να χρησιμοποιηθεί η εικόνα για την αποδοχή των στοιχείων.',
]
EXTRA = [
    ('75da24cbf00a8cb71808d3040d3a0feca4a7bc7eeacde7d4d9dd91292472a4ec', REDUCERS[0][1]),
    ('fd5338df45589d17fdfc924a7f8d82b3cb16807dc6a81fbdf4e26b9fad438a79', REJECTED),
]


@pytest.mark.parametrize("progress", [True, False])
def test_failed_exact_singleton_preserved_without_reusing_generated_facts(monkeypatch, progress):
    case = exposed_case()
    segments, events, reductions = case['segments'], [], []
    reduction_requests = set()
    original = deepcopy(segments)
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_THREADS', '4')
    assert len(REJECTED[0]) == 100

    def respond(phase, request):
        user = request['messages'][-1]['content']
        assert len(user.encode()) <= 3200
        if phase == 'map':
            index = len([event for event in events if event['phase'] == 'map'])
            expected, choice, title = MAPS[index]
            assert digest(request) == expected
            if title is None:
                return length_failure()
            note = OBSERVED_NOTE if choice is None else request['format']['properties']['notes']['enum'][choice]
            return result(notes=note, chapter_title=title)
        if phase == 'reduce':
            index = len(reductions)
            request_key = (request['messages'][0]['content'], user)
            assert request_key not in reduction_requests
            reduction_requests.add(request_key)
            reductions.append(user)
            recorded = REDUCERS + EXTRA
            if index < len(recorded):
                expected, facts = recorded[index]
                if index == len(REDUCERS):
                    # Only the recompression system message changed. Rebuild
                    # the original request to keep the historical hash pinned;
                    # its response is now a counterfactual transport replay.
                    assert request['messages'][0]['content'] == evaluator.expected_recompression_prompt(user)
                    historical = deepcopy(request)
                    historical['messages'][0]['content'] = (
                        evaluator.expected_greek_reduction_prompt() +
                        f" Το κείμενο είναι ήδη σημείωση που έχει συμπτυχθεί. "
                        f"Μην το επαναλάβεις: στόχος έως {max(1, len(user) * 3 // 4)} χαρακτήρες συνολικά στο notes. "
                        "Συνδύασε επαναλαμβανόμενη διατύπωση, κράτησε τα διαφορετικά γεγονότα, "
                        "αριθμούς, πρόσωπα, αρνήσεις και όρους. Μην κόψεις πρόταση.")
                    assert digest(historical) == expected
                else:
                    assert digest(request) == expected
                if progress and index == len(REDUCERS):
                    # Counterfactual successful recompression of the first note.
                    # The failure branch below still replays the actual stalled reply.
                    facts = ['Κλειώ: ψηφιακό φωτοαρχείο συλλόγου, 96 αρχεία, σχεδιαζόμενη δημόσια παρουσίαση.']
                return result(notes=facts)
            # The captured run stopped at the rejected singleton. These three
            # later bounded reductions are controlled, synthetic responses.
            synthetic = [
                (REDUCERS[1][1], ['Ζητήθηκαν μεγαλύτερα γράμματα και έντυπα για ευανάγνωστο υλικό.']),
                (REDUCERS[2][1], ['Δημόσια επιλογή 54 εικόνων, ιδιωτικό αρχείο 72 φωτογραφιών.']),
                (['Κλειώ: ψηφιακό φωτοαρχείο συλλόγου, 96 αρχεία, σχεδιαζόμενη δημόσια παρουσίαση.'], ['Κλειώ: 96 αρχεία για δημόσια παρουσίαση ψηφιακού φωτοαρχείου.']),
            ]
            if not progress and index == 7:
                part = e._summary_source_chunks(segments, source_language='el')[5][1]
                assert user == evaluator.expected_source_request([part])[len(f"[{part['start']:.1f}s] "):]
                # New late split, not part of the old captured run.
                return result(notes=['Ατελής πρόταση'])
            source, facts = synthetic[index - len(recorded)]
            assert user == ' '.join(source)
            return result(notes=facts if progress else source)
        assert phase == 'synthesis' and len(user.encode()) == 3193
        assert 'Κλειώ: 96 αρχεία για δημόσια παρουσίαση ψηφιακού φωτοαρχείου.' in user
        assert 'Ζητήθηκαν μεγαλύτερα γράμματα και έντυπα για ευανάγνωστο υλικό.' in user
        assert 'Δημόσια επιλογή 54 εικόνων, ιδιωτικό αρχείο 72 φωτογραφιών.' in user
        assert user.count(CAPTION) == 1 and user.count(CONTRAST) == 1
        assert not any(fact in user for fact in REJECTED)
        return result(summary='Συνθετική δοκιμή.', key_points=['Όχι αξιολόγηση μοντέλου.'])

    if not progress:
        with pytest.raises(e.EnhancementError, match='complete compact summary reduction facts'):
            run_summary(monkeypatch, 'el', segments, respond, events)
        assert len(reductions) == 8 and reductions.count(CAPTION) == 1
        assert segments == original and events[-1]['phase'] == 'unload'
        return
    answer = run_summary(monkeypatch, 'el', segments, respond, events)
    chunks = e._summary_source_chunks(segments, source_language='el')
    assert segments == original and len(reductions) == 8 and reductions.count(CAPTION) == 1
    assert [c['start'] for c in answer['chapters']] == [g[0]['start'] for g in chunks]
    assert evaluator.source_requests_preserve_source(case, chunks, events)
    effective = evaluator.effective_summary_requests(case, events, chunks)
    assert evaluator.synthesis_inputs_preserved(chunks, effective)
    for wrong in ('', CAPTION.replace('Speaker 1', 'Speaker 2'), REJECTED[0]):
        bad = deepcopy(effective)
        final = bad[-1]['request']['messages'][-1]
        final['content'] = final['content'].replace(CAPTION, wrong)
        assert not evaluator.synthesis_inputs_preserved(chunks, bad)


def test_singleton_retains_complete_source_not_speaker_digits():
    excerpt = CAPTION.split('] ', 1)[1]
    binding = [(CAPTION, excerpt, excerpt + ' Άλλη πρόταση.')]
    assert e._recover_compact_reduction([CAPTION], binding) == CAPTION
    assert evaluator.expected_compact_reduction_recovery([CAPTION], binding) == CAPTION
    with pytest.raises(e._CompactReductionFactAtLimit):
        e._greek_reduction_fact_note({'notes': REJECTED})


@pytest.mark.parametrize('kind', ['missing', 'duplicate', 'quote', 'ambiguous', 'split', 'over_budget'])
def test_singleton_recovery_rejects_unbound_or_incomplete_source(kind):
    excerpt = CAPTION.split('] ', 1)[1]
    note = CAPTION
    bindings = [(note, excerpt, excerpt)]
    if kind == 'missing':
        bindings = []
    elif kind == 'duplicate':
        bindings *= 2
    elif kind == 'quote':
        bindings = [(note, excerpt, '«' + excerpt + '»')]
    elif kind == 'ambiguous':
        bindings = [(note, excerpt, excerpt * 2)]
    elif kind == 'split':
        note = note[:-1]
        bindings = [(note, excerpt[:-1], excerpt)]
    else:
        note = 'α' * 199 + '.'
        bindings = [(note, note, note)]
    with pytest.raises(e.EnhancementError):
        e._recover_compact_reduction([note], bindings)
    with pytest.raises(ValueError):
        evaluator.expected_compact_reduction_recovery([note], bindings)
