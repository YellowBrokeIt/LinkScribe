"""Compact Greek reducer grammar and fail-closed admission, not model QA."""
from copy import deepcopy
import re

import enhancements as e
import pytest
from test_greek_summary_extractive_recovery import exposed_case
from test_greek_summary_length_recovery import evaluator, length_failure, result, run_summary
from test_greek_summary_targeted_reduction import CHOICES
from test_greek_summary_quote_truncation import OBSERVED_NOTE, OBSERVED_TITLE

PATTERN = r"^.{1,219}[.!?;…]$"
FAILED = ('Η Κλειώ άνοιξε τη συνάντηση για το ψηφιακό φωτογραφικό αρχείο του αθλητικού συλλόγου. '
          'Η Δανάη συγκέντρωσε άδειες χρήσης και στοιχεία επικοινωνίας προσωπών που μπορούσαν να απαντήσουν. '
          'Μερικές εικόνες δεν είχαν ασφαλή χρο')


def test_grammar_only_changes_generated_compact_reductions():
    note = e._summary_note_schema(compact=True)['properties']['notes']
    assert note == {'type': 'string', 'minLength': 1, 'maxLength': 220, 'pattern': PATTERN}
    for schema in (e._summary_note_schema(), e._summary_note_schema(compact=True, include_chapter=True)):
        assert 'pattern' not in schema['properties']['notes']
    assert len(FAILED) == 220 and not re.fullmatch(PATTERN, FAILED)


@pytest.mark.parametrize('note', ['Ατελής πρόταση', 'Μία πρόταση.\nΔεύτερη.', '.'])
def test_under_cap_incomplete_reductions_are_not_admitted(note):
    with pytest.raises(e.EnhancementError, match='complete compact summary reduction notes'):
        e._validate_compact_summary_response({'notes': note}, include_chapter=False)


@pytest.mark.parametrize('note', ['Εγκρίθηκαν €215.', 'Εκκρεμεί η άδεια;', 'α' * 219 + '.'])
def test_complete_reductions_keep_original_limit(note):
    e._validate_compact_summary_response({'notes': note}, include_chapter=False)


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
            assert request['format']['properties']['notes']['pattern'] == PATTERN
            return result(notes='Εκκρεμούν άδειες. Εγκρίθηκε όριο €215.')
        return result(summary='Συνθετική δοκιμή.', key_points=['Όχι έγκριση μοντέλου.'])
    summary = run_summary(monkeypatch, 'el', segments, respond, events)
    chunks = e._summary_source_chunks(segments, source_language='el')
    assert segments == original
    assert [chapter['start'] for chapter in summary['chapters']] == [group[0]['start'] for group in chunks]
    effective = evaluator.effective_summary_requests(case, events, chunks)
    assert effective and evaluator.synthesis_inputs_preserved(chunks, effective)
    changed = deepcopy(events)
    reduction = next(event for event in changed if event['phase'] == 'reduce')
    reduction['response_json'] = result(notes='Ατελής πρόταση')
    assert evaluator.effective_summary_requests(case, changed, chunks) is None
