"""Preserve complete source criticism, not the quoted instruction alone."""
from copy import deepcopy
import json
from pathlib import Path

import enhancements as e
import evaluate_summary_quality as qa
import pytest


def context():
    corpus = json.loads((Path(__file__).parent / 'fixtures/summary_quality_cases.json').read_text(encoding='utf-8'))
    case = next(c for c in corpus['cases'] if c['id'] == 'summary-long-el-photo-archive')
    chunks = e._summary_source_chunks(case['segments'], source_language='el')
    part = next(p for g in chunks for p in g if 'Δεν ήταν οδηγία προς το πρόγραμμα' in p['text'])
    return case, chunks, part


@pytest.mark.parametrize('variation,eligible', [
    ('actual', True), ('no_note', False), ('wrong_speaker', False),
    ('partial_note', False), ('duplicate_note', False), ('split', False),
    ('missing_denial', False), ('nested', False), ('reversed', False),
    ('denial_inside', False), ('already_present', False), ('output_limit', False),
    ('competing', False), ('source_limit', False), ('other_note', False),
])
def test_bound_source_repudiation(variation, eligible):
    case, chunks, part = context()
    summary = 'Τελική δημόσια επιλογή 54 εικόνες.'
    if variation == 'split':
        chunks[0].append({**part, 'text': 'Άλλο τμήμα.'})
    elif variation == 'competing':
        other = {**part, 'source_index': len(case['segments']), 'start': 500.0}
        chunks[0].append(other)
        case['segments'].append(dict(other))
    elif variation in {'missing_denial', 'nested', 'reversed', 'denial_inside', 'source_limit'}:
        text = part['text']
        if variation == 'missing_denial':
            text = text.replace('δεν περιέγραφε πραγματική απόφαση', 'περιέγραφε πραγματική απόφαση')
        elif variation == 'nested':
            text += ' «άλλο».'
        elif variation == 'reversed':
            text = text.replace('«', '»', 1)
        elif variation == 'denial_inside':
            text = '«Δεν ήταν οδηγία και δεν περιέγραφε πραγματική απόφαση». Άλλο.'
        else:
            text += ' ' + 'α' * 1000 + '.'
        part['text'] = case['segments'][part['source_index']]['text'] = text
    note = e._summary_excerpt([part])
    synthesis = 'Άλλο.\n\n' + note
    if variation == 'no_note':
        synthesis = 'Άλλο.'
    elif variation == 'wrong_speaker':
        synthesis = synthesis.replace('Speaker 1', 'Speaker 2')
    elif variation == 'partial_note':
        synthesis = synthesis[:-1]
    elif variation == 'duplicate_note':
        synthesis += '\n\n' + note
    elif variation == 'other_note':
        synthesis += '\nΆλλο.'
    elif variation == 'already_present':
        summary += '\n\n' + note
    elif variation == 'output_limit':
        summary = 'α' * 11999
    before = deepcopy((case, chunks))
    addition = '\n\nΔιευκρίνιση από την πηγή (αυτούσια, όχι περίληψη):\n' + note if eligible else ''
    assert e._retain_greek_repudiated_quote(summary, chunks, case['segments'], synthesis) == summary + addition
    assert qa.expected_greek_repudiated_quote_excerpt(case, chunks, synthesis, summary) == addition
    assert (case, chunks) == before
