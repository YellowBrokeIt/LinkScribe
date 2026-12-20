from dataclasses import dataclass
from types import SimpleNamespace
import hashlib

import numpy as np
import pytest
from qa_asr_physical import RATE, partition, split_native


def test_exact_full_coverage_and_no_mutation():
    a = np.r_[np.ones(5*RATE), np.zeros(2*RATE), np.full(5*RATE, .00001), np.zeros(RATE)]
    old = a.copy()
    assert partition(a) == [(0, 6*RATE), (6*RATE, len(a))]
    assert np.array_equal(a, old)


@pytest.mark.parametrize('length', [1, RATE, 30*RATE, 31*RATE+17, 91*RATE+3])
def test_continuous_quiet_speech_never_dropped(length):
    a = np.full(length, .00001, dtype=np.float32)
    p = partition(a)
    assert p[0][0] == 0 and p[-1][1] == length
    assert all(0 < b-a <= 30*RATE for a, b in p)
    assert all(b == c for (_, b), (c, _) in zip(p, p[1:]))


def test_silence_and_noise_preserve_all_samples():
    assert partition(np.zeros(8*RATE)) == [(0, 4*RATE), (4*RATE, 8*RATE)]
    assert partition(np.ones(8*RATE)) == [(0, 8*RATE)]


@pytest.mark.parametrize('a', [np.array([]), np.array([np.nan]), np.zeros((2,2))])
def test_invalid_audio(a):
    with pytest.raises(ValueError):
        partition(a)


@dataclass
class Segment:
    start: float
    end: float
    seek: int
    text: str


def test_native_projection_preserves_every_slice_and_raw_hypothesis():
    audio = np.r_[np.ones(5*RATE), np.zeros(2*RATE), np.ones(5*RATE)]
    calls, events = [], []
    def native(a, **opts):
        calls.append((a.copy(), opts))
        return (x for x in [Segment(1, 2, 0, 'same')]), SimpleNamespace(language='el')
    original = {'language': None, 'beam_size': 5}
    gen, info = split_native(native, audio, original, events,
                             lambda a,b,d: (a,min(b,d)), lambda a: hashlib.sha256(a.tobytes()).hexdigest())
    result = list(gen)
    assert info.language == 'el' and [(x.start,x.end,x.text) for x in result] == [(1,2,'same'),(7,8,'same')]
    assert np.array_equal(np.concatenate([c[0] for c in calls]), audio)
    assert calls[0][1] == original and calls[1][1] == {**original, 'language': 'el'}
    assert [e['segments'][0]['start'] for e in events] == [1,1]


def test_native_report_is_json_serializable():
    import json
    audio = np.r_[np.ones(5*RATE), np.zeros(2*RATE), np.ones(5*RATE)]
    events = []
    def native(a, **opts):
        return (x for x in [Segment(np.float64(1), np.float64(2), np.int64(0), 'speech')]), SimpleNamespace(language='en')
    gen, _ = split_native(native, audio, {'language': 'en'}, events,
                          lambda a,b,d: (a,min(b,d)), lambda a: hashlib.sha256(a.tobytes()).hexdigest())
    list(gen)
    restored = json.loads(json.dumps(events))
    assert restored[0]['end_sample'] == restored[1]['start_sample'] == 6*RATE
    assert restored[0]['segments'][0]['seek'] == 0
