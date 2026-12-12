"""Bounded source fallback for an actual rejected structured reducer response."""
from copy import deepcopy
import hashlib

import enhancements as e
import pytest
from test_greek_summary_extractive_recovery import exposed_case, historical_reducer_case
from test_greek_summary_length_recovery import evaluator, length_failure, result, run_summary
from test_greek_summary_quote_truncation import OBSERVED_NOTE, OBSERVED_TITLE
from test_greek_summary_targeted_reduction import CHOICES

# Actual 4989505, independent QA 47467648945, artifact 15909474932.
# The second fact hit 100 characters; both generated facts lost the €215 limit.
REJECTED = [
    'Προσωπική επαφή με τον αθλητικό σύλλογο για ψηφιακό φωτογραφικό αρχείο.',
    'Συγκέντρωση άδειων χρήσης και στοιχείων επικοινωνίας προσωπικών προσώπων για απάντηση στην ερώτησης.',
]
LIMIT = '[speaker="Speaker 2"] Για τις εκτυπώσεις και τα απαραίτητα υλικά είχε εγκριθεί ανώτατο όριο €215.'


def test_actual_cap_failure_retains_source_numeric_fact(monkeypatch):
    case = historical_reducer_case()
    segments, events, selected, reductions = case['segments'], [], [], []
    original = deepcopy(segments)
    chunks = e._summary_source_chunks(segments, source_language='el')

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
            if len(reductions) == 1:
                assert hashlib.sha256(user.encode()).hexdigest() == 'e605f4336c4e8c7e9ff8c4fdddbcec7ce0e9f9e880ba43fc2f80be829a1d8e4f'
                assert LIMIT in user and len(REJECTED[1]) == 100
                return result(notes=REJECTED)
            # This distinct later reduction was never reached by the parent.
            assert user == selected[6].split('] ', 1)[1]
            return result(notes=['Ζητήθηκαν μεγαλύτερα γράμματα και έντυπα.'])
        assert phase == 'synthesis'
        assert user.startswith(LIMIT + '\n\n')
        assert not any(fact in user for fact in REJECTED)
        assert 'Δύο εθελοντές είχαν επιβεβαιώσει' in user
        assert 'Άλλοι τρεις είχαν εκφράσει ενδιαφέρον' in user
        assert len(user.encode()) == 3187
        return result(summary='Η παρουσίαση εκκρεμεί.', key_points=['Το όριο ήταν €215.'])

    answer = run_summary(monkeypatch, 'el', segments, respond, events)
    assert segments == original
    assert [len(text.encode()) for text in reductions] == [1105, 367]
    assert [chapter['start'] for chapter in answer['chapters']] == [group[0]['start'] for group in chunks]
    effective = evaluator.effective_summary_requests(case, events, chunks)
    assert evaluator.source_requests_preserve_source(case, chunks, events)
    assert evaluator.synthesis_inputs_preserved(chunks, effective)
    for wrong in ('', LIMIT.replace('215', '251'), REJECTED[0]):
        changed = deepcopy(effective)
        final = changed[-1]['request']['messages'][-1]
        final['content'] = final['content'].replace(LIMIT, wrong)
        assert not evaluator.synthesis_inputs_preserved(chunks, changed)


def test_complete_numeric_notes_preserve_order_and_speaker():
    group = ['[speaker="Reader 9"] Η αίθουσα εγκρίθηκε.', 'Το όριο ήταν €215.', 'Ήρθαν 12 άτομα.']
    excerpts = ['Η αίθουσα εγκρίθηκε.', group[1], group[2]]
    selections = list(zip(group, excerpts, excerpts))
    expected = group[1] + ' ' + group[2]
    assert e._recover_compact_reduction(group, selections) == expected
    assert evaluator.expected_compact_reduction_recovery(group, selections) == expected
    # A number in the speaker label alone is not numeric speech evidence.
    with pytest.raises(e.EnhancementError):
        e._recover_compact_reduction(group[:1] + ['Άλλη απόφαση.'], selections[:1] + [('Άλλη απόφαση.', 'Άλλη απόφαση.', 'Άλλη απόφαση.')])


@pytest.mark.parametrize('kind', ['missing', 'duplicate', 'quote', 'ambiguous', 'split', 'over_budget', 'too_many_numbers'])
def test_unbound_or_oversized_source_recovery_fails_closed(kind):
    group = ['Η αίθουσα εγκρίθηκε.', 'Το όριο ήταν €215.']
    selections = [(note, note, note) for note in group]
    if kind == 'missing':
        selections.pop()
    elif kind == 'duplicate':
        selections.append(selections[0])
    elif kind == 'quote':
        selections[1] = (group[1], group[1], '«' + group[1] + '»')
    elif kind == 'ambiguous':
        selections[1] = (group[1], group[1], group[1] * 2)
    elif kind == 'split':
        selections[1] = (group[1], '€215', group[1])
    elif kind == 'over_budget':
        group[1] = '215 ' + 'α' * 195 + '.'
        selections[1] = (group[1], group[1], group[1])
    else:
        group = ['1 άτομο.', '2 άτομα.', '3 άτομα.']
        selections = [(note, note, note) for note in group]
    with pytest.raises(e.EnhancementError):
        e._recover_compact_reduction(group, selections)
    with pytest.raises(ValueError):
        evaluator.expected_compact_reduction_recovery(group, selections)


def test_cap_response_itself_remains_rejected():
    with pytest.raises(e._CompactReductionFactAtLimit):
        e._greek_reduction_fact_note({'notes': REJECTED})
    for bad in ([REJECTED[1]], [REJECTED[1], REJECTED[1]], ['Ατελής', REJECTED[1]]):
        with pytest.raises(e.EnhancementError) as caught:
            e._greek_reduction_fact_note({'notes': bad})
        assert not isinstance(caught.value, e._CompactReductionFactAtLimit)
