"""Compact Greek structured reducer: actual clipped responses and independent accounting."""
from copy import deepcopy

import enhancements as e
import pytest
from test_greek_summary_extractive_recovery import exposed_case
from test_greek_summary_length_recovery import evaluator, length_failure, result, run_summary
from test_greek_summary_targeted_reduction import CHOICES
from test_greek_summary_quote_truncation import OBSERVED_NOTE, OBSERVED_TITLE

# Actual b3f9a89, artifact 15853319863; punctuation grammar admitted truncated words.
CLIPPED = 'Μερικές εικόνες δεν είχαν ασφαλή χρ.'
ELLIPSIS = 'Δύο εθελοντές επιβεβαιώθηκαν για βοήθηση, ενώ τρεις άλλοι έχουν εκφρ…'


def test_grammar_only_changes_generated_compact_reductions():
    schema = e._summary_note_schema(compact=True)
    assert schema == evaluator.expected_greek_reduction_schema()
    spec = schema['properties']['notes']
    assert spec['maxItems'] == 2 and spec['items']['maxLength'] == 100
    for other in (e._summary_note_schema(), e._summary_note_schema(compact=True, include_chapter=True)):
        assert other['properties']['notes']['type'] == 'string'


@pytest.mark.parametrize('notes', [CLIPPED, ELLIPSIS, [ELLIPSIS], ['Ατελής πρόταση'],
    ['Ατελής...'], ['Μία πρόταση.\nΔεύτερη.'], ['.'], [], ['α' * 99 + '.'],
    ['Εγκρίθηκαν €215.', 'Εγκρίθηκαν €215!'], ['Α.', 'Β.', 'Γ.']])
def test_invalid_reduction_facts_are_not_admitted(notes):
    with pytest.raises(e.EnhancementError):
        e._greek_reduction_fact_note({'notes': notes})


def test_complete_reduction_facts_preserve_exact_join():
    facts = ['Εγκρίθηκαν €215.', 'Εκκρεμεί η άδεια;']
    assert e._greek_reduction_fact_note({'notes': facts}) == {'notes': ' '.join(facts)}


def test_reducer_response_must_match_schema_and_independent_accounting(monkeypatch):
    case = exposed_case()
    segments, events, selected = case['segments'], [], []
    original = deepcopy(segments)
    def respond(phase, request):
        if phase == 'map':
            if not events:
                return length_failure()
            choice = CHOICES[len(selected)]
            note = (OBSERVED_NOTE if choice is None else request['format']['properties']['notes']['enum'][choice])
            selected.append(note)
            return result(notes=note, chapter_title=OBSERVED_TITLE if choice is None else 'Ενότητα')
        if phase == 'reduce':
            assert request['format'] == evaluator.expected_greek_reduction_schema()
            return result(notes=['Εκκρεμούν άδειες.', 'Εγκρίθηκε όριο €215.'])
        return result(summary='Συνθετική δοκιμή.', key_points=['Όχι έγκριση μοντέλου.'])
    summary = run_summary(monkeypatch, 'el', segments, respond, events)
    chunks = e._summary_source_chunks(segments, source_language='el')
    assert segments == original
    assert [chapter['start'] for chapter in summary['chapters']] == [group[0]['start'] for group in chunks]
    effective = evaluator.effective_summary_requests(case, events, chunks)
    assert effective and evaluator.synthesis_inputs_preserved(chunks, effective)
    for bad in (CLIPPED, [ELLIPSIS], ['α' * 99 + '.'], ['Εγκρίθηκαν €215.', 'Εγκρίθηκαν €215!']):
        changed = deepcopy(events)
        reduction = next(event for event in changed if event['phase'] == 'reduce')
        reduction['response_json'] = result(notes=bad)
        assert evaluator.effective_summary_requests(case, changed, chunks) is None
