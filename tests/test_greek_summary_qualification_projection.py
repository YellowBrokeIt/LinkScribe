"""Preserve actual omitted source qualification without rewriting model output."""
from copy import deepcopy
import json
from pathlib import Path

import enhancements as e
import evaluate_summary_quality as qa
import pytest

# Actual ranked synthesis trial 49602164349, artifact 16909387637.
# This is the generated overview, not an independently approved summary.
ACTUAL = (
    'Ομάδα παραλάβει 96 αρχεία από παλιές συλλογές και ζητά δημόσια παρουσίαση. '
    'Το ανώτατο όριο για εκτυπώσεις και απαραίτητα υλικά είναι €215, με προσφορά €128.40 που δεν έχει δεχθεί. '
    '54 από 72 φωτογραφίες έχουν απαιτούμενη άδεια για δημόσια παρουσίαση, 6 άρνηση και 12 εκκρεμείς.'
)
SELECTED = (
    'Την ίδια ώρα επιβεβαιώθηκε η αίθουσα ανάγνωσης του συλλόγου για τις 3 Νοεμβρίου στις 17:30. '
    'Αυτή ήταν η τελική ημερομηνία και ώρα και αντικαθιστούσε την αρχική πρόταση της 26ης Οκτωβρίου.'
)
QUALIFICATION = 'Το όριο των €215 παρέμενε ίδιο και καμία πληρωμή δεν είχε αναφερθεί.'
MARKER = '\n[Source qualification] '
LABEL = '\n\nΔιευκρίνιση από την πηγή (αυτούσια, όχι περίληψη):\n'


def context():
    corpus = json.loads((Path(__file__).parent / 'fixtures/summary_quality_cases.json').read_text(encoding='utf-8'))
    case = next(c for c in corpus['cases'] if c['id'] == 'summary-long-el-photo-archive')
    chunks = e._summary_source_chunks(case['segments'], source_language='el')
    part = next(p for g in chunks for p in g if p['start'] == 810.5)
    assert part['text'].startswith(SELECTED) and part['text'].endswith(QUALIFICATION)
    note = '[speaker="Speaker 2"] ' + SELECTED
    selections = [(note, SELECTED, part['text'])]
    synthesis = 'Εισαγωγή.\n\n' + note + MARKER + QUALIFICATION + '\n\nΤέλος.'
    return case, chunks, part, selections, synthesis


def test_actual_ranked_overview_omission_preserves_whole_source_turn():
    case, chunks, part, selections, synthesis = context()
    before = deepcopy(chunks)
    expected = LABEL + '[810.5s] [speaker="Speaker 2"] ' + part['text']
    assert QUALIFICATION not in ACTUAL
    assert e._retain_compact_source_qualification(ACTUAL, chunks, selections, synthesis) == ACTUAL + expected
    assert qa.expected_compact_source_qualification(case, chunks, synthesis, ACTUAL) == expected
    assert chunks == before and chunks[-2][0]['text'] == part['text']
    already = ACTUAL + ' ' + QUALIFICATION
    assert e._retain_compact_source_qualification(already, chunks, selections, synthesis) == already
    assert qa.expected_compact_source_qualification(case, chunks, synthesis, already) == ''


@pytest.mark.parametrize('kind', ['missing_marker', 'duplicate_marker', 'wrong_speaker', 'partial_sentence',
                                  'changed_amount', 'duplicate_turn', 'competing_turn', 'split_turn',
                                  'quoted_turn', 'oversized_turn', 'absent_selection', 'duplicate_selection',
                                  'summary_limit'])
def test_ambiguous_unbound_or_oversized_qualification_is_not_projected(kind):
    case, chunks, part, selections, synthesis = context()
    summary = ACTUAL
    if kind == 'missing_marker':
        synthesis = synthesis.replace(MARKER, ' ')
    elif kind == 'duplicate_marker':
        synthesis += MARKER + QUALIFICATION
    elif kind == 'wrong_speaker':
        synthesis = synthesis.replace('Speaker 2', 'Speaker 3')
    elif kind == 'partial_sentence':
        synthesis = synthesis.replace(QUALIFICATION, QUALIFICATION.rstrip('.'))
    elif kind == 'changed_amount':
        synthesis = synthesis.replace('€215', '€251')
    elif kind == 'duplicate_turn':
        chunks[-2].append({**part})
    elif kind == 'competing_turn':
        chunks[-2].append({**part, 'source_index': 0, 'start': 0.5,
                           'text': part['text'] + ' Άλλη δήλωση.'})
    elif kind == 'split_turn':
        chunks[-2].append({**part, 'text': 'Άλλο τμήμα της ίδιας ομιλίας.'})
    elif kind == 'quoted_turn':
        part['text'] += ' «Παράδειγμα.»'
        selections[0] = (*selections[0][:2], part['text'])
    elif kind == 'oversized_turn':
        part['text'] += ' ' + 'α' * 1000 + '.'
        selections[0] = (*selections[0][:2], part['text'])
    elif kind == 'absent_selection':
        selections = []
    elif kind == 'duplicate_selection':
        selections *= 2
    elif kind == 'summary_limit':
        summary = 'α' * 11999
    assert e._retain_compact_source_qualification(summary, chunks, selections, synthesis) == summary
