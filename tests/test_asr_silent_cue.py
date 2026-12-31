import copy

import numpy as np
import pytest

from asr_coverage_review import RATE, review_regions, review_warning


def pcm(offset=2):
    audio = np.zeros(40 * RATE, dtype=np.float32)
    audio[offset*RATE:(offset+1)*RATE] = 0.1
    audio[int((offset+1.5)*RATE):(offset+3)*RATE] = -0.1
    return audio


@pytest.mark.parametrize('offset', [2, 29])
@pytest.mark.parametrize('text', ['Original words', 'Αρχικά λόγια'])
def test_silence_only_cue_does_not_hide_sound(offset, text):
    audio = pcm(offset)
    segments = [{'start': offset+1.05, 'end': offset+1.45, 'text': text}]
    original = copy.deepcopy(segments)
    assert review_regions(audio, segments) == [(offset*RATE, (offset+3)*RATE, 'uncovered_sound')]
    assert 'Original recognized text retained.' in review_warning(audio, segments)
    assert segments == original


@pytest.mark.parametrize('cues, expected', [
    ([(3.05, 3.25), (3.26, 3.49)], True),
    ([(3.05, 3.35), (3.2, 3.45)], True),
    ([(2.0, 2.25), (3.05, 3.45)], True),
    ([(2.0, 2.26), (3.05, 3.45)], False),
    ([(2.95, 3.4)], False),
    ([(3.1, 3.7)], False),
    ([(2, 5)], False),
    ([(0, 1)], True),
])
def test_existing_conservative_overlap_and_union(cues, expected):
    segments = [{'start': a, 'end': b, 'text': 'Original'} for a, b in cues]
    assert bool(review_regions(pcm(), segments)) is expected


def test_nonzero_background_is_not_digital_silence():
    audio = pcm()
    audio[3*RATE:int(3.5*RATE)] = 0.000001
    segments = [{'start': 3.05, 'end': 3.45, 'text': 'Original'}]
    assert review_regions(audio, segments) == []
