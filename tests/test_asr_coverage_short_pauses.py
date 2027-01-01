"""Short digital pauses must not consume the cue's sound coverage budget."""
import json

import numpy as np
import pytest

from asr_coverage_review import FRAME, RATE, review_regions, review_warning


def pcm(sparse=False):
    audio = np.zeros(12 * RATE, dtype=np.float32)
    for a, b in [(1, 2.5), (3, 4.5), (6, 9)]:
        audio[int(a*RATE):int(b*RATE):FRAME if sparse else 1] = -0.01
    return audio


@pytest.mark.parametrize('intervals, uncovered', [
    ([(2.5, 3)], True),
    ([(2.375, 3)], True),
    ([(2.5, 3.125)], True),
    ([(2.375, 3.125)], True),
    ([(2.375, 3.25)], False),
    ([(2.25, 2.75), (2.875, 3.125)], False),
    ([(2.375, 2.75), (2.625, 3.125)], True),
    ([(2.375, 2.75), (2.875, 3.125)], True),
    ([(1, 4.5)], False),
    ([(1.125, 1.5)], False),
])
def test_short_pause_does_not_hide_uncovered_sound(intervals, uncovered):
    audio = pcm()
    rows = [dict(start=a, end=b, text='λέξεις') for a,b in intervals+[(6, 9)]]
    before = audio.tobytes(), json.dumps(rows)
    expected = [(RATE, int(4.5*RATE), 'uncovered_sound')] if uncovered else []
    assert review_regions(audio, rows) == expected
    warning = review_warning(audio, rows)
    assert bool(warning) == uncovered
    if uncovered:
        assert '00:00:01–00:00:05' in warning
        assert 'Original recognized text retained' in warning
    assert (audio.tobytes(), json.dumps(rows)) == before


def test_sparse_nonzero_frames_keep_full_frame_coverage():
    audio = pcm(sparse=True)
    rows = [dict(start=a, end=b, text='words') for a,b in [(1.125, 1.5), (6, 9)]]
    assert review_regions(audio, rows) == []
