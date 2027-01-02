"""Invalid PCM cannot establish a source-review hint from repeat scores."""
import numpy as np
import pytest
import asr_coverage_review as review


@pytest.mark.parametrize('duration', [8, 12, 31])
@pytest.mark.parametrize('bad', [np.nan, np.inf, -np.inf])
@pytest.mark.parametrize('position', ['head', 'tail'])
def test_invalid_pcm_rejects_repeat_advisory(duration, bad, position):
    # Four independent native cues, sufficient time span and high scores.
    # The invalid sample can be outside the warned interval or in the
    # partial final frame; neither is valid recording evidence.
    audio = np.full(duration * review.RATE + 1, 0.001, np.float32)
    audio[0 if position == 'head' else -1] = bad
    rows = [dict(start=i*2, end=i*2+2, text='Επαναλαμβανόμενη φράση.') for i in range(4)]
    before = audio.tobytes(), repr(rows)
    assert review.review_warning(audio, rows, no_speech_scores=[0.99]*4) is None
    assert (audio.tobytes(), repr(rows)) == before


@pytest.mark.parametrize('duration', [8, 12, 31])
def test_finite_pcm_preserves_repeat_advisory(duration):
    audio = np.full(duration * review.RATE + 1, 0.001, np.float32)
    rows = [dict(start=i*2, end=i*2+2, text='Repeated phrase.') for i in range(4)]
    warning = review.review_warning(audio, rows, no_speech_scores=[0.99]*4)
    assert '00:00:00–00:00:08' in warning
    assert 'Original recognized text retained' in warning
    assert review.review_warning(audio, rows, no_speech_scores=[0.1]*4) is None
