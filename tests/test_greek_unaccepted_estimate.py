"""Preserve actual estimate status, without altering generated summary prose."""
from copy import deepcopy
import json
from pathlib import Path

import enhancements as e
import evaluate_summary_quality as qa
import pytest

LABEL = '\n\nΔιευκρίνιση από την πηγή (αυτούσια, όχι περίληψη):\n'
FIRST = 'Για τις εκτυπώσεις και τα απαραίτητα υλικά είχε εγκριθεί ανώτατο όριο €215.'
ESTIMATE = 'Η προσφορά των €128.40 ήταν μια αρχική εκτίμηση για συγκεκριμένες διαστάσεις και δεν είχε ακόμη γίνει δεκτή.'
PAYMENT = 'Δεν είχε πραγματοποιηθεί πληρωμή και το τελικό έξοδο παρέμενε άγνωστο.'
NOTE = FIRST + ' ' + ESTIMATE
RAW = 'Ανώτατο όριο εκτυπώσεων €215, προσφορά €128.40 αρχική εκτίμηση.'


def context():
    corpus = json.loads((Path(__file__).parent / 'fixtures/summary_quality_cases.json').read_text(encoding='utf-8'))
    case = next(c for c in corpus['cases'] if c['id'] == 'summary-long-el-photo-archive')
    chunks = e._summary_source_chunks(case['segments'], source_language='el')
    part = next(p for group in chunks for p in group if p['start'] == 270.5)
    note = e._compact_selected_note_text(e._summary_prefix(part) + NOTE)
    return case, chunks, part, note


def test_exact_estimate_and_unpaid_status_preserved():
    case, chunks, part, note = context()
    original = deepcopy((case, chunks))
    addition = LABEL + e._summary_prefix(part) + NOTE + ' ' + PAYMENT
    actual = e._retain_greek_unaccepted_estimate(RAW, chunks, case['segments'], note)
    assert actual == RAW + addition
    assert qa.expected_greek_unaccepted_estimate_excerpt(case, chunks, note, RAW) == addition
    assert e._retain_greek_unaccepted_estimate(actual, chunks, case['segments'], note) == actual
    assert (case, chunks) == original


@pytest.mark.parametrize('kind', ['missing_note', 'repeated_note', 'wrong_speaker', 'partial_note',
                                  'quoted', 'hypothetical', 'split', 'competing', 'quoted_competing',
                                  'source_mismatch', 'offset_mismatch', 'speaker_mismatch',
                                  'summary_limit', 'already_present', 'missing_payment', 'accepted'])
def test_does_not_infer_or_duplicate_status(kind):
    case, chunks, part, note = context()
    summary = RAW
    if kind == 'missing_note':
        note = 'Άλλο θέμα.'
    elif kind == 'repeated_note':
        note += '\n\n' + note
    elif kind == 'wrong_speaker':
        note = note.replace('Speaker 2', 'Speaker 1')
    elif kind == 'partial_note':
        note = note[:-1]
    elif kind in {'quoted', 'hypothetical', 'missing_payment', 'accepted'}:
        text = part['text']
        if kind == 'quoted':
            text = '«' + text + '»'
        elif kind == 'hypothetical':
            text = 'Υποθετικό παράδειγμα. ' + text
        elif kind == 'missing_payment':
            text = text.replace(PAYMENT, '')
        else:
            text = text.replace('δεν είχε ακόμη γίνει δεκτή', 'είχε ήδη γίνει δεκτή')
        part['text'] = text
        case['segments'][part['source_index']]['text'] = text
    elif kind == 'split':
        chunks[0].append({**part, 'text': 'Άλλο τμήμα.'})
    elif kind in {'competing', 'quoted_competing'}:
        other = {**part, 'source_index': len(case['segments']), 'start': 271.5,
                 'text': NOTE if kind == 'competing' else '«' + NOTE + '»'}
        case['segments'].append(dict(other))
        chunks[0].append(other)
    elif kind == 'source_mismatch':
        case['segments'][part['source_index']]['text'] += ' Άλλο θέμα.'
    elif kind == 'offset_mismatch':
        part['start'] += 1
    elif kind == 'speaker_mismatch':
        case['segments'][part['source_index']]['speaker'] = 'Speaker 3'
    elif kind == 'summary_limit':
        summary = 'α' * 11999
    elif kind == 'already_present':
        summary += ' ' + ESTIMATE + ' ' + PAYMENT
    assert e._retain_greek_unaccepted_estimate(summary, chunks, case['segments'], note) == summary
    assert qa.expected_greek_unaccepted_estimate_excerpt(case, chunks, note, summary) == ''
