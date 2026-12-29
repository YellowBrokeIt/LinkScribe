"""Advisory timestamp admission cannot throw on malformed numeric cues."""
from copy import deepcopy
from fractions import Fraction

import numpy as np
import pytest

from asr_coverage_review import RATE, review_regions, review_warning


def fixture():
    audio = np.zeros(12 * RATE, dtype=np.float32)
    audio[:3 * RATE] = 0.001
    audio[8 * RATE:11 * RATE] = 0.001
    rows = [dict(start=0.0, end=2.0, text='Καλημέρα from the original recording.')]
    return audio, rows


@pytest.mark.parametrize('bad', [10**1000, -(10**1000), Fraction(10**1000, 3),
                                 float('nan'), float('inf'), -float('inf'), True, '1'])
@pytest.mark.parametrize('field', ['start', 'end'])
def test_invalid_timestamp_is_not_advisory_evidence(bad, field):
    audio, rows = fixture()
    rows[0][field] = bad
    before = audio.tobytes(), repr(rows)
    assert review_regions(audio, rows) == []
    assert review_warning(audio, rows, no_speech_scores=[0.99]) is None
    assert (audio.tobytes(), repr(rows)) == before


@pytest.mark.parametrize('bad', [10**1000, -(10**1000), Fraction(10**1000, 3)])
def test_short_audio_repeat_branch_rejects_overflow(bad):
    audio = np.ones(8 * RATE, np.float32)
    rows = [dict(start=float(i*2), end=float(i*2+2), text='Same words.') for i in range(4)]
    rows[-1]['end'] = bad
    assert review_warning(audio, rows, no_speech_scores=[0.99]*4) is None


@pytest.mark.parametrize('number', [float, int, np.float32, np.float64, np.int64, Fraction])
def test_valid_numeric_timestamp_types_keep_advisory(number):
    audio, rows = fixture()
    rows[0]['start'], rows[0]['end'] = number(0), number(2)
    before = deepcopy(rows), audio.tobytes()
    assert review_regions(audio, rows) == [(8*RATE, 11*RATE, 'uncovered_sound')]
    assert '00:00:08–00:00:11' in review_warning(audio, rows)
    assert (rows, audio.tobytes()) == before


def test_repeat_advisory_on_short_audio_is_preserved():
    audio = np.ones(8 * RATE, np.float32)
    rows = [dict(start=float(i*2), end=float(i*2+2), text='Καλημέρα.') for i in range(4)]
    warning = review_warning(audio, rows, no_speech_scores=[0.99]*4)
    assert '00:00:00–00:00:08' in warning
    assert review_warning(audio, rows, no_speech_scores=[0.99, 0.99, 0.1, 0.99]) is None
