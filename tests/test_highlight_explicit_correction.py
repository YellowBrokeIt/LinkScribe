"""Explicit first-person corrections keep the claim they qualify."""
import math

import pytest

import source_highlights as h


CORRECTIONS = [
    'Διορθώνω: δεν εγκρίθηκαν 900 ευρώ, μόνο 90 ευρώ.',
    'Να διορθώσω κάτι: δεν εγκρίθηκαν 900 ευρώ, μόνο 90 ευρώ.',
    'Διορθώνω αυτό που είπα: δεν εγκρίθηκαν 900 ευρώ, μόνο 90 ευρώ.',
    'Let me correct that: the approved budget is only 90 euros, not 900.',
    'I need to correct that: the approved budget is only 90 euros, not 900.',
]


def segments(texts):
    return [dict(start=i * 3.25, end=i * 3.25 + 3, text=t)
            for i, t in enumerate(texts)]


@pytest.mark.parametrize('correction', CORRECTIONS)
def test_explicit_correction_keeps_claim_under_budget_pressure(correction):
    source = segments(['Routine inventory record. ' * 150,
                       'The draft listed 900 euros. ' * 100,
                       (correction + ' ') * 3,
                       'Warehouse storage details. ' * 150])
    result = h.select_highlights(source)
    h.validate_highlights(result, source)
    assert any({1, 2}.issubset(e['segment_indices']) for e in result['excerpts'])
    budget = min(h.MAX_EXCERPT_BYTES, max(3000, math.ceil(
        sum(len(s['text'].encode('utf-8')) for s in source) * .4)))
    assert sum(len(e['text'].encode('utf-8')) for e in result['excerpts']) <= budget
    assert h.WHOLE_NOTICE not in result['warnings']


@pytest.mark.parametrize('text', [
    'Διορθώνω το αρχείο κάθε πρωί.',
    'Θέλω να διορθώσω το πρόγραμμα αύριο.',
    'Let me correct the spelling in the file.',
    'I need to correct the spreadsheet tomorrow.',
])
def test_ordinary_editing_is_not_a_mandatory_dependency(text):
    assert h._passages(segments(['The earlier item is complete.', text])) == [(0, 0), (1, 1)]


def test_split_explicit_correction_opening_stays_with_antecedent():
    source = segments(['The earlier amount was 900 euros.', 'Let me',
                       'correct that: only 90 euros were approved.'])
    assert h._passages(source) == [(0, 2)]
