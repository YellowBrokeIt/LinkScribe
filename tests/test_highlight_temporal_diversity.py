"""Dense early dialogue should not consume the time-diversity bonus."""
import copy

import pytest
import source_highlights as h


PHRASES = (
    'The team agreed to review the archive.',
    'The board did not approve the request.',
    'We discussed the project schedule.',
    'The committee reviewed documents and staffing.',
    'They cannot publish this material.',
    'We need more time for the delivery.',
    'The workshop discussed regional storage, transport and new volunteers.',
    'Correction: the files must remain private.',
    'No.',
    'This decision is conditional on written permission.',
    'The equipment was moved into storage.',
    'We received the earlier material.',
    'The meeting moved to Friday.',
    'The archive includes several recordings.',
)
ORDER = (2, 3, 0, 9, 7, 2, 11, 1, 11, 10, 5, 12, 1, 3, 4, 0, 5, 9, 2, 8,
         10, 11, 6, 11, 0, 9, 0, 9, 4, 4, 6, 3, 2, 13, 1, 9, 8, 11, 12, 9,
         0, 11, 5, 9, 5, 4, 2, 6, 4, 12, 13, 10, 8, 2, 4, 13, 4, 10, 11, 2)


def source(offset=0):
    starts = [i * 4 if i < 50 else 500 + (i - 50) * 20 for i in range(len(ORDER))]
    return [dict(start=t + offset, end=t + offset + 2, text=PHRASES[j])
            for t, j in zip(starts, ORDER)]


def indices(result):
    return [tuple(x['segment_indices']) for x in result['excerpts']]


@pytest.mark.parametrize('offset', [0, 1500])
def test_sparse_late_dialogue_has_a_time_diversity_opportunity(offset):
    rows = source(offset)
    before = copy.deepcopy(rows)
    result = h.select_highlights(rows)
    h.validate_highlights(result, rows)
    assert rows == before
    assert any(e['start'] >= 500 + offset for e in result['excerpts'])
    assert any(e['start'] < 200 + offset for e in result['excerpts'])
    budget = min(h.MAX_EXCERPT_BYTES, max(3000, (sum(len(r['text'].encode()) for r in rows) * 2 + 4) // 5))
    assert sum(len(e['text'].encode()) for e in result['excerpts']) <= budget


def test_long_overlapping_end_does_not_move_passage_anchors():
    rows = source()
    expected = indices(h.select_highlights(rows))
    rows[0]['end'] = 20000
    result = h.select_highlights(rows)
    h.validate_highlights(result, rows)
    assert indices(result) == expected


def test_coincident_starts_retain_ordinal_fallback():
    rows = [dict(start=0, end=2, text=PHRASES[j]) for j in ORDER]
    result = h.select_highlights(rows)
    h.validate_highlights(result, rows)
    assert indices(result) == [tuple(range(1, 6)), tuple(range(24, 31)), tuple(range(33, 50))]
