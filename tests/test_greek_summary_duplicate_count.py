"""Bounded earlier source count evidence; no new model inference."""
from copy import deepcopy
import json
from pathlib import Path

import enhancements as e
import evaluate_summary_quality as qa
import pytest

SENTENCE = 'Βρήκε 24 επιπλέον αντίγραφα εικόνων που υπήρχαν ήδη στη συλλογή, οπότε οι διαφορετικές φωτογραφίες ήταν 72.'
LABEL = '\n\nΠρογενέστερο απόσπασμα πηγής (αυτούσιο, όχι περίληψη):\n'
RAW = 'Συνάντηση για ψηφιακό φωτογραφικό αρχείο αθλητικού συλλόγου με 96 αρχεία από παλιές συλλογές. Τελική δημόσια επιλογή 54 εικόνες από 72 διαφορετικές φωτογραφίες.'


def groups(speech=SENTENCE):
    parts = [{'start': 45.5, 'source_index': 0, 'speaker': 'Speaker 1', 'text': speech},
             {'start': 855.5, 'source_index': 1, 'text': 'Τελική απόφαση.'}]
    return [[parts[0]], [parts[1]]]


def check(chunks, summary, expected):
    parts = sorted((p for group in chunks for p in group), key=lambda p: p['source_index'])
    by_index = {p['source_index']: p for p in reversed(parts)}
    case = {'segments': [by_index[i] for i in range(len(by_index))]}
    before = deepcopy(chunks)
    assert e._retain_greek_duplicate_count_context(summary, chunks) == summary + expected
    assert qa.expected_greek_duplicate_count_excerpt(case, chunks, summary) == expected
    assert chunks == before


def test_actual_frozen_source_and_missing_count():
    corpus = json.loads((Path(__file__).parent / 'fixtures/summary_quality_cases.json').read_text(encoding='utf-8'))
    case = next(c for c in corpus['cases'] if c['id'] == 'summary-long-el-photo-archive')
    chunks = e._summary_source_chunks(case['segments'], source_language='el')
    assert SENTENCE in case['segments'][1]['text']
    expected = LABEL + '[45.5s] [speaker="Speaker 1"] ' + SENTENCE
    assert e._retain_greek_duplicate_count_context(RAW, chunks) == RAW + expected
    assert qa.expected_greek_duplicate_count_excerpt(case, chunks, RAW) == expected


@pytest.mark.parametrize('speech', [SENTENCE, 'Έγινε έλεγχος. ' + SENTENCE + ' Άλλη δήλωση.',
    'Εντοπίστηκαν 24 επιπλέον αντίγραφα αρχείων, οπότε τα διαφορετικά αρχεία ήταν 80.'])
def test_literal_sentence_and_attribution(speech):
    sentence = speech.removeprefix('Έγινε έλεγχος. ').removesuffix(' Άλλη δήλωση.')
    check(groups(speech), RAW, LABEL + '[45.5s] [speaker="Speaker 1"] ' + sentence)


@pytest.mark.parametrize('speech', [SENTENCE[:-1], '«' + SENTENCE + '»', 'Αν ' + SENTENCE,
    'Υποθετικό παράδειγμα. ' + SENTENCE, SENTENCE + ' ' + SENTENCE,
    SENTENCE.replace('επιπλέον αντίγραφα', 'πρωτότυπα'), SENTENCE.replace('οπότε', 'αλλά'),
    SENTENCE.replace('24', '2.4'), SENTENCE.replace('24', '0'),
    SENTENCE.replace('εικόνων', 'α' * 250)])
def test_no_partial_quoted_ambiguous_or_oversized_projection(speech):
    check(groups(speech), RAW, '')


@pytest.mark.parametrize('summary,added', [(RAW + ' 24.', False), (RAW + ' 124.', True),
    (RAW + ' ' + SENTENCE, False), ('α' * 11999, False)])
def test_missing_integer_and_public_output_cap(summary, added):
    check(groups(), summary, LABEL + '[45.5s] [speaker="Speaker 1"] ' + SENTENCE if added else '')


@pytest.mark.parametrize('kind', ['split', 'competing', 'closing', 'competing_closing', 'duplicate_and_unique'])
def test_unique_whole_earlier_source_binding(kind):
    chunks = groups()
    part = chunks[0][0]
    another = {**part, 'source_index': 2, 'text': SENTENCE.replace('24', '25')}
    if kind == 'split':
        chunks[0].append({**part, 'text': 'Άλλο τμήμα.'})
    elif kind == 'competing':
        chunks[0].append(another)
    elif kind == 'closing':
        chunks.reverse()
    elif kind == 'competing_closing':
        chunks[-1].append(another)
    else:
        part['text'] += ' ' + SENTENCE
        chunks[0].append(another)
    check(chunks, RAW, '')
