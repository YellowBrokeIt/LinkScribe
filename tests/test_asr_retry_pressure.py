import shutil
import numpy as np
import pytest
from qa_asr_retry_pressure import profile, trial_options, stress_pcm, RATE, FIRST, LAST, FILLER


def test_counts_native_messages_without_counting_http_polling():
    result = profile(['Processing segment at 00:27.340', 'HTTP GET 200',
                      'Compression ratio threshold is not met with temperature 0.0 (2.9 > 2.4)',
                      'Log probability threshold is not met with temperature 0.2',
                      'Processing segment at 57:56.160'])
    assert result == {'native_window_starts_seconds': [27.34, 3476.16],
                      'threshold_failure_messages': {'Compression ratio:0.0': 1, 'Log probability:0.2': 1}}


def test_only_one_changed_option():
    original = {'beam_size': 5, 'vad_filter': False, 'condition_on_previous_text': False}
    assert trial_options(original, 'baseline') == original
    assert trial_options(original, 'penalty') == dict(original, repetition_penalty=1.1)
    assert 'repetition_penalty' not in original
    with pytest.raises(ValueError):
        trial_options({'repetition_penalty': 1.0}, 'penalty')
    with pytest.raises(ValueError):
        trial_options(original, 'invalid')


@pytest.mark.skipif(not (shutil.which('espeak-ng') or shutil.which('espeak')) or not shutil.which('ffmpeg'), reason='synthesis unavailable')
def test_stress_fixture_deterministic(tmp_path):
    a, ref = stress_pcm(tmp_path)
    b, ref2 = stress_pcm(tmp_path)
    assert a.dtype == np.int16 and np.array_equal(a, b)
    assert not a[:3*RATE].any() and not a[-2*RATE:].any()
    assert a[3*RATE:-2*RATE].any()
    assert 60 < len(a)/RATE < 180
    assert ref == ref2 == ' '.join([FIRST] + [FILLER]*6 + [LAST])
