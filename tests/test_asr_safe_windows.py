import numpy as np
import pytest
from asr_safe_windows import safe_windows, RATE, FRAME, MAX_SPAN


def recording(*seconds):
    blocks = []
    for i, s in enumerate(seconds):
        blocks.append(np.full(round(s * RATE), 0.1 if i % 2 == 0 else 0, dtype=np.float32))
    return np.concatenate(blocks)


def test_exact_coverage_and_silent_cuts():
    x = recording(16, 1, 10, 1, 10, 1, 10)
    original = x.copy()
    spans = safe_windows(x, 'en')
    assert spans == [(0, 264000), (264000, 440000), (440000, 616000), (616000, len(x))]
    assert np.array_equal(np.concatenate([x[a:b] for a,b in spans]), original)
    assert np.array_equal(x, original)
    for a,b in spans[1:]:
        assert not x[a-4800:a+4800].any()
    assert all(0 < b-a <= MAX_SPAN for a,b in spans)


@pytest.mark.parametrize('language,kwargs', [('auto', {}), ('fr', {}), ('en', {'speaker_timing':True}), ('el', {'timestamp_retry':True})])
def test_unsupported_paths_fall_back(language, kwargs):
    assert safe_windows(recording(20,1,20), language, **kwargs) is None


@pytest.mark.parametrize('x', [recording(31,1,10), recording(12,1,31), recording(31), recording(20,0.5,20), np.zeros(40*RATE,np.float32), recording(20,1,5)])
def test_no_forced_cuts(x):
    assert safe_windows(x, 'en') is None


def test_quiet_speech_is_not_silence():
    x = recording(20,1,20)
    x[20*RATE:21*RATE] = np.nextafter(np.float32(0), np.float32(1))
    assert safe_windows(x,'el') is None


def test_silence_across_scan_boundary():
    x = recording(29.5,1,20)
    assert safe_windows(x,'el') == [(0,30*RATE),(30*RATE,len(x))]


def test_partial_frame_preserved():
    x = np.concatenate([recording(20,1,20), np.ones(FRAME-1,np.float32)])
    assert safe_windows(x,'en')[-1][1] == len(x)


@pytest.mark.parametrize('value', [np.nan, np.inf, -np.inf])
def test_nonfinite_data_falls_back(value):
    x = np.concatenate([recording(20,1,20), np.array([value],np.float32)])
    assert safe_windows(x,'en') is None
    x[-1] = 0
    x[0] = value
    assert safe_windows(x,'en') is None


def test_invalid_shape_or_type():
    x = recording(20,1,20)
    assert safe_windows(x.reshape(2,-1),'en') is None
    assert safe_windows(x.astype(np.float64),'en') is None
    assert safe_windows(list(x[:20]),'en') is None
