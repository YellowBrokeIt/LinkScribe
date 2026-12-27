"""High no-speech repeat advice needs independently timed cue evidence."""
import json
from itertools import combinations
import random

import numpy as np
import pytest

from asr_coverage_review import RATE, review_warning


def warning(bounds, text='Repeated phrase in the recording.', scores=None):
    audio = np.full(30 * RATE, 0.001, np.float32)
    rows = [dict(start=a, end=b, text=text) for a, b in bounds]
    before = audio.tobytes(), json.dumps(rows)
    result = review_warning(audio, rows, no_speech_scores=scores if scores is not None else [0.87] * len(rows))
    assert (audio.tobytes(), json.dumps(rows)) == before
    return result


@pytest.mark.parametrize('bounds', [
    [(1, 7), (1, 8), (1, 9), (1, 10)],
    [(1, 8), (1.1, 8.1), (1.2, 8.2), (1.3, 8.3)],
    [(1, 7), (1.1, 7.1), (7, 9), (9, 11)],
    [(1, 7), (2, 8), (3, 9), (4, 10)],
    [(1, 8), (1, 1.01), (1.001, 1.011), (1.002, 1.012)],
])
def test_overlapping_variants_not_four_independent_events(bounds):
    assert warning(bounds) is None


@pytest.mark.parametrize('bounds', [
    [(1, 3), (3, 5), (5, 7), (7, 9)],
    [(1, 3.1), (3, 5.1), (5, 7.1), (7, 9)],
    [(1, 10), (1, 3), (3, 5), (5, 7), (7, 9)],
    [(1, 3), (1, 3.1), (3, 5), (5, 7), (7, 9)],
])
@pytest.mark.parametrize('text', ['Repeated phrase in the recording.', 'Επαναλαμβανόμενη φράση στην ηχογράφηση.'])
def test_four_independent_events_still_warn(bounds, text):
    assert 'Original recognized text retained' in warning(bounds, text)


def test_low_score_still_breaks_run():
    assert warning([(1, 3), (3, 5), (5, 7), (7, 9), (9, 11)], scores=[0.87, 0.87, 0.1, 0.87, 0.87]) is None


def test_core_scheduling_matches_brute_force():
    from asr_coverage_review import _four_independent_cues, TOLERANCE
    rng = random.Random(801)
    for _ in range(300):
        intervals = {(a, a + rng.randint(1, RATE * 2)) for a in
                     (rng.randint(0, RATE * 4) for _ in range(rng.randint(1, 9)))}
        cores = []
        for a, b in intervals:
            trim = min(TOLERANCE // 2, (b-a)//4)
            cores.append((a+trim, b-trim))
        expected = any(all(x[1] <= y[0] for x, y in zip(group, group[1:]))
                       for group in (sorted(c) for c in combinations(cores, 4)))
        assert _four_independent_cues(intervals) == expected
