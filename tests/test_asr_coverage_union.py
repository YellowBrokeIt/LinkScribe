"""Coverage advice uses the union of recognized cue samples, not cue positions."""
import json
import random

import numpy as np
import pytest

from asr_coverage_review import RATE, TOLERANCE, review_regions, review_warning


def pcm():
    audio = np.zeros(20*RATE, np.float32)
    audio[:3*RATE] = 0.001
    audio[8*RATE:12*RATE] = 0.001
    audio[15*RATE:18*RATE] = 0.001
    return audio


def cue(a, b):
    return dict(start=a, end=b, text='λέξεις')


@pytest.mark.parametrize('middle,uncovered', [
    ([(9, 9.125)], True),
    ([(9, 9.125), (10, 10.125)], True),
    ([(8, 8.25), (11.75, 12)], False),
    ([(9, 9.25), (9.125, 9.25)], True),
    ([(9, 9.25), (10, 10.125)], False),
    ([(9, 9.375)], False),
    ([(8, 8.25)], True),
    ([(11.75, 12)], True),
    ([(8, 12)], False),
    ([], True),
])
def test_union_not_position(middle, uncovered):
    audio = pcm()
    rows = [cue(0, 3), *(cue(a, b) for a,b in middle), cue(15, 18)]
    before = audio.tobytes(), json.dumps(rows)
    expected = [(8*RATE, 12*RATE, 'uncovered_sound')] if uncovered else []
    assert review_regions(audio, rows) == expected
    warning = review_warning(audio, rows, no_speech_scores=[0.1]*len(rows))
    assert bool(warning) == uncovered
    if uncovered:
        assert '00:00:08–00:00:12' in warning
        assert 'Original recognized text retained' in warning
    assert (audio.tobytes(), json.dumps(rows)) == before


def test_one_long_cue_can_cover_separate_islands():
    audio = pcm()
    assert review_regions(audio, [cue(0, 18)]) == []
    assert review_regions(audio, [cue(2.875, 15.125)]) == [
        (0, 3*RATE, 'uncovered_sound'), (15*RATE, 18*RATE, 'uncovered_sound')]


def test_against_independent_sample_mask():
    # Binary-fraction timestamps land exactly on sample boundaries.
    rng = random.Random(389)
    audio = pcm()
    islands = [(0, 3*RATE), (8*RATE, 12*RATE), (15*RATE, 18*RATE)]
    for _ in range(60):
        intervals = sorted((start, min(160, start+rng.randrange(1, 8)))
                           for start in (rng.randrange(160) for _ in range(rng.randrange(1, 45))))
        covered = np.zeros(len(audio), dtype=bool)
        rows = []
        for a,b in intervals:
            covered[a*(RATE//8):b*(RATE//8)] = True
            rows.append(cue(a/8, b/8))
        expected = [(a,b,'uncovered_sound') for a,b in islands
                    if np.count_nonzero(covered[a:b]) <= TOLERANCE]
        assert review_regions(audio, rows) == expected
