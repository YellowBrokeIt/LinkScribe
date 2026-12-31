"""Advisory coverage for a single sound island bounded by digital silence."""
import numpy as np
import pytest
from asr_coverage_review import RATE, review_regions, review_warning


def pcm(a, b, duration=12):
    audio = np.zeros(duration * RATE, dtype=np.float32)
    audio[a:b] = 0.001
    return audio


def cue(a, b, text='An example recognized cue'):
    return dict(start=a, end=b, text=text)


@pytest.mark.parametrize('start,end', [(2, 6), (0.6, 4), (7, 11.4)])
@pytest.mark.parametrize('language,text', [('en', 'An example cue'), ('el', 'Ένα παράδειγμα κειμένου')])
def test_isolated_uncovered_sound(start, end, language, text):
    a, b = round(start * RATE), round(end * RATE)
    audio = pcm(a, b)
    segments = [cue(0, 0.5, text)] if start >= 0.6 else [cue(11.5, 12, text)]
    before = audio.tobytes(), [dict(s) for s in segments]
    assert review_regions(audio, segments) == [(a, b, 'uncovered_sound')]
    warning = review_warning(audio, segments)
    assert 'may be non-speech' in warning and 'Original recognized text retained' in warning
    assert (audio.tobytes(), segments) == before


@pytest.mark.parametrize('a,b,segments', [
    (0, 6, [cue(8, 9)]),  # no leading pause
    (2, 12, [cue(0, 1)]),  # no trailing pause
    (0.58, 6, [cue(8, 9)]),
    (2, 11.42, [cue(0, 1)]),
    (2, 3.98, [cue(0, 1)]),  # shorter than minimum
    (2, 6, [cue(2, 6)]),
    (2, 6, [cue(3, 3.26)]),  # existing overlap tolerance unchanged
    (0, 12, [cue(0, 1)]),
])
def test_conservative_negative_controls(a, b, segments):
    assert review_regions(pcm(round(a*RATE), round(b*RATE)), segments) == []


def test_isolated_sound_with_tiny_overlap_still_reviewable():
    audio = pcm(2*RATE, 6*RATE)
    assert review_regions(audio, [cue(3, 3.25)]) == [(2*RATE, 6*RATE, 'uncovered_sound')]


def test_nonfinite_and_nonzero_background_still_excluded():
    audio = pcm(2*RATE, 6*RATE)
    audio[-1] = np.nan
    assert review_regions(audio, [cue(0, 1)]) == []
    audio = pcm(2*RATE, 6*RATE)
    audio[audio == 0] = np.nextafter(np.float32(0), np.float32(1))
    assert review_regions(audio, [cue(0, 1)]) == []
