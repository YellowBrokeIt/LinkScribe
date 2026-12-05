"""Replay the actual a9de3be short singleton failure, not fresh inference."""
from copy import deepcopy
import pytest

from test_greek_summary_extractive_recovery import exposed_case
from test_greek_summary_length_recovery import evaluator, length_failure, result, run_summary
from test_greek_financial_reduction import CHOICES, QUOTE_NOTE, FINANCE
import enhancements as e

# Actual a9de3be, QA 47487228524, summary artifact 15920091357.
FIRST_FACTS = [
    'Κλειώ άνοιξε συνάντηση για ψηφιακό φωτογραφικό αρχείο αθλητικού συλλόγου.',
    'Ομάδα παραλάβει 96 αρχεία από παλιές συλλογές και θέλει δημόσια παρουσίαση.',
]
REJECTED = [
    'Στις λεζάντες θα περιγραφόταν ό,τι μπορούσε να υποστηριχθεί από την εικόνα και τα συνοδευτικά στοιχ.',
    'Προτείνεται να χρησιμοποιηθεί η εικόνα για την αποδοχή των στοιχείων.',
]
CAPTION = '[speaker="Speaker 1"] Στις λεζάντες θα περιγραφόταν ό,τι μπορούσε να υποστηριχθεί από την εικόνα και τα συνοδευτικά στοιχεία.'


def test_actual_short_singleton_is_not_reduced_when_larger_group_follows(monkeypatch):
    case = exposed_case()
    segments, events, selected, reductions = case['segments'], [], [], []
    original = deepcopy(segments)
    def respond(phase, request):
        user = request['messages'][-1]['content']
        if phase == 'map':
            if not events:
                return length_failure()
            choice = CHOICES[len(selected)]
            note = QUOTE_NOTE if choice is None else request['format']['properties']['notes']['enum'][choice]
            selected.append(note)
            return result(notes=note, chapter_title='Ενότητα')
        if phase == 'reduce':
            reductions.append(user)
            if len(reductions) == 1:
                assert len(user.encode()) == 923
                return result(notes=FIRST_FACTS)
            if user == CAPTION:
                return result(notes=REJECTED)
            assert len(user.encode()) > 300 and CAPTION not in user
            # Synthetic replies only for changed inputs. Retain two explicit
            # facts here to exercise bounded synthesis, not to grade meaning.
            return result(notes=['Δύο εθελοντές επιβεβαίωσαν, τρεις δεν είχαν οριστικοποιήσει ώρα.',
                                 'Η αίθουσα επιβεβαιώθηκε για 3 Νοεμβρίου στις 17:30.'])
        assert phase == 'synthesis'
        assert CAPTION in user and FINANCE in user
        assert not any(fact in user for fact in REJECTED)
        assert len(user.encode()) <= 3200
        return result(summary='Η παρουσίαση εκκρεμεί.', key_points=['Το όριο ήταν €215.'])
    answer = run_summary(monkeypatch, 'el', segments, respond, events)
    assert segments == original and len(reductions) == 2
    chunks = e._summary_source_chunks(segments, source_language='el')
    assert [chapter['start'] for chapter in answer['chapters']] == [group[0]['start'] for group in chunks]
    assert evaluator.source_requests_preserve_source(case, chunks, events)
    effective = evaluator.effective_summary_requests(case, events, chunks)
    assert evaluator.synthesis_inputs_preserved(chunks, effective)
    bad = deepcopy(effective)
    final = bad[-1]['request']['messages'][-1]
    final['content'] = final['content'].replace(CAPTION, '')
    assert not evaluator.synthesis_inputs_preserved(chunks, bad)


@pytest.mark.parametrize('kind,expected', [
    ('exact_capacity', True), ('insufficient', False), ('protected', False),
    ('ambiguous', False), ('unbound', False), ('oversized', False),
    ('multiple', False), ('no_excess', False), ('combined', True),
])
def test_deferral_requires_short_unique_source_and_estimated_later_capacity(kind, expected):
    # UTF-8 bytes, not character length; separators count toward headroom.
    note = 'α' * 150
    group = [note]
    selections = [(note, note, note)]
    later = [(['β' * 200], False)]
    excess = 100
    if kind == 'insufficient':
        excess = 101
    elif kind == 'protected':
        later[0] = (later[0][0], True)
    elif kind == 'ambiguous':
        selections *= 2
    elif kind == 'unbound':
        selections = []
    elif kind == 'oversized':
        group[0] += 'x'
        selections = [(group[0], group[0], group[0])]
    elif kind == 'multiple':
        group.append('another')
    elif kind == 'no_excess':
        excess = 0
    elif kind == 'combined':
        later = [(['β' * 100, 'γ' * 75], False), (['δ' * 174], False)]
    assert e._compact_defer_short_selection(group, later, selections, excess) is expected
