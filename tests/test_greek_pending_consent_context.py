"""Preserve a source-bound distinction without pretending it is generated prose."""
from copy import deepcopy
import json
from pathlib import Path

import enhancements as e
import evaluate_summary_quality as qa
import pytest

LABEL = '\n\nΔιευκρίνιση από την πηγή (αυτούσια, όχι περίληψη):\n'
COUNTS = ('Από τις 72 διαφορετικές φωτογραφίες, 54 είχαν την απαιτούμενη άδεια για τη συγκεκριμένη δημόσια παρουσίαση. '
          'Για 6 υπήρχε άρνηση και για 12 δεν είχε ακόμη δοθεί απάντηση.')
QUALIFICATION = ('Η ομάδα δεν ερμήνευσε τη σιωπή ως συγκατάθεση και δεν παρουσίασε τις 12 εκκρεμείς '
                 'περιπτώσεις σαν να είχαν απορριφθεί οριστικά.')
RAW = 'Τελική δημόσια επιλογή 54 εικόνες από 72 διαφορετικές φωτογραφίες.'


def context():
    corpus = json.loads((Path(__file__).parent / 'fixtures/summary_quality_cases.json').read_text(encoding='utf-8'))
    case = next(c for c in corpus['cases'] if c['id'] == 'summary-long-el-photo-archive')
    chunks = e._summary_source_chunks(case['segments'], source_language='el')
    part = next(p for g in chunks for p in g if p['start'] == 765.5)
    note = e._compact_selected_note_text(e._summary_prefix(part) + COUNTS)
    return case, chunks, part, note


def test_actual_source_qualification_remains_separate():
    case, chunks, part, note = context()
    before = deepcopy(chunks)
    expected = LABEL + e._summary_excerpt([part])
    assert QUALIFICATION in part['text'] and QUALIFICATION not in RAW
    assert e._retain_greek_pending_consent_context(RAW, chunks, note) == RAW + expected
    assert qa.expected_greek_pending_consent_excerpt(case, chunks, note, RAW) == expected
    assert chunks == before
    assert e._retain_greek_pending_consent_context(RAW + expected, chunks, note) == RAW + expected


@pytest.mark.parametrize('kind', ['missing_note', 'duplicate_note', 'wrong_speaker', 'partial_note',
                                  'quoted', 'hypothetical', 'split', 'closing', 'competing',
                                  'summary_limit', 'source_limit', 'already_present', 'missing_qualification'])
def test_refuses_unbound_or_redundant_projection(kind):
    case, chunks, part, note = context()
    summary = RAW
    if kind == 'missing_note':
        note = 'Άλλο θέμα.'
    elif kind == 'duplicate_note':
        note = note + '\n\n' + note
    elif kind == 'wrong_speaker':
        note = note.replace('Speaker 1', 'Speaker 2')
    elif kind == 'partial_note':
        note = note[:-1]
    elif kind in {'quoted', 'hypothetical', 'source_limit', 'missing_qualification'}:
        text = part['text']
        if kind == 'quoted':
            text = '«' + text + '»'
        elif kind == 'hypothetical':
            text = 'Υποθετικό παράδειγμα. ' + text
        elif kind == 'source_limit':
            text += ' ' + 'α' * 1000 + '.'
        else:
            text = text.replace(QUALIFICATION, '')
        part['text'] = text
        case['segments'][part['source_index']]['text'] = text
    elif kind == 'split':
        chunks[0].append({**part, 'text': 'Άλλο τμήμα.'})
    elif kind == 'closing':
        group = next(g for g in chunks if part in g)
        chunks.remove(group)
        chunks.append(group)
    elif kind == 'competing':
        other = {**part, 'start': 766.5, 'source_index': len(case['segments'])}
        case['segments'].append(dict(other))
        chunks[0].append(other)
    elif kind == 'summary_limit':
        summary = 'α' * 11999
    elif kind == 'already_present':
        summary += ' ' + QUALIFICATION
    assert e._retain_greek_pending_consent_context(summary, chunks, note) == summary
    assert qa.expected_greek_pending_consent_excerpt(case, chunks, note, summary) == ''


@pytest.mark.parametrize('kind', ['same_speaker', 'quoted_duplicate', 'hypothetical_duplicate',
                                  'closing_duplicate', 'different_speaker', 'partial_duplicate'])
def test_compact_note_requires_unique_source_even_without_qualification(kind):
    case, chunks, part, note = context()
    other = {**part, 'start': 766.5, 'source_index': len(case['segments']), 'text': COUNTS}
    if kind == 'quoted_duplicate':
        other['text'] = '«' + COUNTS + '»'
    elif kind == 'hypothetical_duplicate':
        other['text'] = 'Υποθετικό παράδειγμα. ' + COUNTS
    elif kind == 'different_speaker':
        other['speaker'] = 'Speaker 2'
    elif kind == 'partial_duplicate':
        other['text'] = COUNTS[:-1]
    case['segments'].append(dict(other))
    group = chunks[-1] if kind == 'closing_duplicate' else next(g for g in chunks if part in g)
    group.append(other)
    addition = LABEL + e._summary_excerpt([part]) if kind in {'different_speaker', 'partial_duplicate'} else ''
    assert e._retain_greek_pending_consent_context(RAW, chunks, note) == RAW + addition
    assert qa.expected_greek_pending_consent_excerpt(case, chunks, note, RAW) == addition
