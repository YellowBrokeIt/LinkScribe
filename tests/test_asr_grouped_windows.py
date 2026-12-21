import pytest
from asr_grouped_windows import coalesce_windows


def test_fallback_preserved():
    assert coalesce_windows(None, max_samples=30) is None


def test_coalesce_english_geometry():
    lengths = [121760, 157600, 98240, 137760, 160000, 111840]
    spans = []; pos = 0
    for length in lengths:
        spans.append((pos, pos+length)); pos += length
    assert coalesce_windows(spans, max_samples=480000) == [(0,377600),(377600,787200)]


def test_exact_cap_and_unmergeable_tail():
    assert coalesce_windows([(0,10),(10,30),(30,31)], max_samples=30) == [(0,30),(30,31)]


@pytest.mark.parametrize('spans', [[(1,2)],[(0,10),(11,12)],[(0,10),(9,12)],[(0,31)],[(0,0)],[(0,-1)]])
def test_malformed_geometry_rejected(spans):
    with pytest.raises(ValueError):
        coalesce_windows(spans, max_samples=30)


def test_random_complete_source_coverage():
    import random
    rng = random.Random(17)
    for _ in range(1000):
        spans = []; pos = 0
        for _ in range(rng.randrange(2,100)):
            length = rng.randrange(1,31)
            spans.append((pos,pos+length)); pos += length
        actual = coalesce_windows(spans, max_samples=30)
        if pos <= 30:
            assert actual is None
            continue
        assert actual[0][0] == 0 and actual[-1][1] == pos
        assert all(0 < b-a <= 30 for a,b in actual)
        assert all(a[1] == b[0] for a,b in zip(actual,actual[1:]))
        assert set(b for a,b in actual) <= set(b for a,b in spans)
        assert all(b[1]-a[0] > 30 for a,b in zip(actual,actual[1:]))


def test_adapter_integration_preserves_pcm_and_fallback():
    from dataclasses import dataclass
    from types import SimpleNamespace
    import numpy as np
    from asr_safe_windows import RATE, MAX_SPAN, safe_windows
    from asr_window_recognition import transcribe_windows
    @dataclass
    class Segment:
        start: float
        end: float
        text: str
    pcm = np.tile(np.r_[np.ones(7*RATE,np.float32),np.zeros(RATE,np.float32)],6)
    opts = dict(language='en', beam_size=5, vad_filter=False, no_speech_threshold=.6,
                condition_on_previous_text=False, word_timestamps=False)
    calls=[]
    def native(audio, **kwargs):
        assert kwargs==opts
        calls.append(audio)
        return iter([Segment(1,2,'speech')]), SimpleNamespace(language='en')
    transform=lambda spans:coalesce_windows(spans,max_samples=MAX_SPAN)
    expected=transform(safe_windows(pcm,'en'))
    result,_=transcribe_windows(native,pcm,opts,bound=lambda a,b,d:(a,b),window_transform=transform)
    assert [s.start for s in result]==[1+a/RATE for a,b in expected]
    assert len(calls)==len(expected) and np.array_equal(np.concatenate(calls),pcm)
    calls.clear()
    noisy=pcm+.001
    result,_=transcribe_windows(native,noisy,opts,bound=lambda a,b,d:(a,b),window_transform=transform)
    assert list(result)==[Segment(1,2,'speech')] and len(calls)==1 and calls[0] is noisy
