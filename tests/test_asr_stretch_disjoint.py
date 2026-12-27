"""A nested timing alternative is not an independent repeated utterance."""
import json
import random

import numpy as np
import pytest

from asr_coverage_review import RATE, review_regions, review_warning


def cue(a, b, text='Five words in a sentence'):
    return dict(start=a, end=b, text=text)


def audio():
    value = np.zeros(32 * RATE, np.float32)
    for a, b in [(1, 5), (8, 12), (15, 19), (24, 28)]:
        value[a * RATE:b * RATE] = 0.001
    return value


@pytest.mark.parametrize('rows', [
    [cue(1, 19), cue(1, 5), cue(24, 28, 'Unrelated words cover the tail')],
    [cue(1, 19), cue(8, 12), cue(24, 28, 'Unrelated words cover the tail')],
    [cue(1, 19), cue(18, 21), cue(24, 28, 'Unrelated words cover the tail')],
    [cue(0, 3), cue(1, 19), cue(24, 28, 'Unrelated words cover the tail')],
])
def test_overlapping_short_cue_cannot_establish_stretched_repeat(rows):
    pcm = audio()
    before = pcm.tobytes(), json.dumps(rows)
    assert review_regions(pcm, rows) == []
    assert review_warning(pcm, rows) is None
    assert before == (pcm.tobytes(), json.dumps(rows))


@pytest.mark.parametrize('rows,expected', [
    ([cue(1, 5), cue(8, 28)], (8, 28)),
    ([cue(1, 19), cue(24, 28)], (1, 19)),
    ([cue(1, 19), cue(8, 9), cue(19, 23), cue(24, 28, 'Different words cover the tail')], (1, 19)),
    ([cue(1, 5, ' Πέντε  λέξεις σε μία πρόταση '), cue(8, 28, 'πέντε λέξεις σε μία πρόταση')], (8, 28)),
])
def test_disjoint_comparator_preserves_advice(rows, expected):
    assert review_regions(audio(), rows) == [(*[x * RATE for x in expected], 'stretched_repeat')]


def test_short_overlap_does_not_hide_longer_disjoint_comparator():
    rows = [cue(1, 19), cue(8, 9), cue(24, 28)]
    assert review_regions(audio(), rows) == [(RATE, 19 * RATE, 'stretched_repeat')]


def test_many_intervals_match_independent_brute_force():
    # All rows use one phrase. The oracle compares every other interval,
    # separately verifies the original duration and acoustic-island rules.
    rng = random.Random(971)
    pcm = audio()
    islands = [(1, 5), (8, 12), (15, 19), (24, 28)]
    for _ in range(60):
        intervals = sorted((a, rng.randint(a+1, 31)) for a in
                           [rng.randrange(30) for _ in range(40)])
        expected = []
        for a, b in intervals:
            if sum(min(b, y)-max(a, x) >= 2 for x, y in islands) < 2:
                continue
            if any((d <= a or c >= b) and b-a >= max(2.5*(d-c), d-c+5)
                   for c, d in intervals):
                expected.append((a*RATE, b*RATE, 'stretched_repeat'))
        # Raw diagnostic avoids the three-area display limit; uncovered sound
        # is independent of the stretched-repeat comparison.
        from asr_coverage_review import _all_review_regions
        actual = [r for r in _all_review_regions(pcm, [cue(a,b) for a,b in intervals])
                  if r[2] == 'stretched_repeat']
        assert actual == sorted(expected)
