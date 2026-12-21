from dataclasses import dataclass
from types import SimpleNamespace

import numpy as np
import pytest

from asr_window_recognition import recognition_windows, transcribe_windows
from asr_safe_windows import RATE


@dataclass
class Segment:
    start: float
    end: float
    text: str
    no_speech_prob: float = .2
    tokens: tuple = (1, 2)


class Iterator:
    def __init__(self, values):
        self.values = iter(values)
        self.closed = 0
        self.consumed = 0

    def __iter__(self):
        return self

    def __next__(self):
        value = next(self.values)
        self.consumed += 1
        if isinstance(value, Exception):
            raise value
        return value

    def close(self):
        self.closed += 1


def audio():
    return np.concatenate([np.full(20*RATE,.1,np.float32),np.zeros(RATE,np.float32),
                           np.full(20*RATE,.2,np.float32)])


def options(language='en'):
    return dict(language=language,beam_size=5,vad_filter=False,no_speech_threshold=.6,
                condition_on_previous_text=False,word_timestamps=False)


def bound(a,b,d):
    if not 0 <= a < b or a >= d:
        raise ValueError('invalid native interval')
    return a,min(b,d)


class Native:
    def __init__(self, batches=None, languages=None):
        self.batches = batches or [[Segment(.1,1.,'one')],[Segment(.2,2.,'two')]]
        self.languages = languages or ['en']*len(self.batches)
        self.calls = []

    def __call__(self, x, **kwargs):
        i = len(self.calls)
        it, info = Iterator(self.batches[i]), SimpleNamespace(language=self.languages[i])
        self.calls.append((x,kwargs,it,info))
        return it,info


@pytest.mark.parametrize('language',['en','el'])
def test_exact_projection_and_lazy_consumption(language):
    x = audio(); original=x.copy(); opts=options(language)
    n=Native(languages=[language]*2)
    gen,info=transcribe_windows(n,x,opts,bound=bound)
    assert len(n.calls)==1 and n.calls[0][2].consumed==0 and info is n.calls[0][3]
    got=list(gen)
    assert got==[Segment(.1,1.,'one'),Segment(20.7,22.5,'two')]
    assert np.array_equal(np.concatenate([c[0] for c in n.calls]),original)
    assert np.array_equal(x,original) and all(np.shares_memory(x,c[0]) for c in n.calls)
    assert all(c[1]==opts and c[2].closed==1 for c in n.calls)


@pytest.mark.parametrize('change,flags', [({'language':None},{}),({'language':'fr'},{}),
    ({'word_timestamps':True},{}),({'condition_on_previous_text':True},{}),({'vad_filter':True},{}),
    ({'initial_prompt':'context'},{}),({'task':'translate'},{}),({}, {'speaker_timing':True}),
    ({}, {'timestamp_retry':True})])
def test_unsupported_exact_native_fallback(change,flags):
    x=audio(); opts=dict(options(),**change); n=Native()
    gen,info=transcribe_windows(n,x,opts,bound=bound,**flags)
    assert len(n.calls)==1 and n.calls[0][0] is x and n.calls[0][1]==opts
    assert gen is n.calls[0][2] and info is n.calls[0][3]
    gen.close()


def test_nonzero_noise_falls_back_unchanged():
    x=audio(); x[x==0]=np.nextafter(np.float32(0),np.float32(1)); n=Native()
    gen,_=transcribe_windows(n,x,options(),bound=bound)
    assert n.calls[0][0] is x and gen is n.calls[0][2]
    gen.close()


@pytest.mark.parametrize('read_first',[False,True])
def test_close_before_or_during_iteration(read_first):
    n=Native(); gen,_=transcribe_windows(n,audio(),options(),bound=bound)
    if read_first: next(gen)
    gen.close(); gen.close()
    assert len(n.calls)==1 and n.calls[0][2].closed==1


def test_late_native_failure_closes_both():
    n=Native([[Segment(.1,1,'one')],[RuntimeError('native failed')]])
    gen,_=transcribe_windows(n,audio(),options(),bound=bound)
    assert next(gen).text=='one'
    with pytest.raises(RuntimeError,match='native failed'): next(gen)
    assert [c[2].closed for c in n.calls]==[1,1]


def test_later_language_mismatch_rejected_and_closed():
    n=Native(languages=['en','el']); gen,_=transcribe_windows(n,audio(),options(),bound=bound)
    assert next(gen).text=='one'
    with pytest.raises(ValueError,match='different language'): next(gen)
    assert [c[2].closed for c in n.calls]==[1,1]


def test_first_language_mismatch_rejected_and_closed():
    n=Native(languages=['el','en']); gen,_=transcribe_windows(n,audio(),options(),bound=bound)
    with pytest.raises(ValueError,match='different language'): next(gen)
    assert len(n.calls)==1 and n.calls[0][2].closed==1


def test_local_bounds_before_projection():
    n=Native([[Segment(20,25,'tail')],[Segment(.1,.2,'next')]])
    gen,_=transcribe_windows(n,audio(),options(),bound=bound)
    got=list(gen); assert got[0].end==20.5 and got[1].start==20.6
    n=Native([[Segment(21,22,'out of window')]])
    gen,_=transcribe_windows(n,audio(),options(),bound=bound)
    with pytest.raises(ValueError,match='invalid native interval'): next(gen)
    assert n.calls[0][2].closed==1


def test_no_text_filter_or_probability_change():
    n=Native([[Segment(.1,1,'  ',.9)],[Segment(.2,2,'quiet speech',.95)]])
    gen,_=transcribe_windows(n,audio(),options(),bound=bound)
    assert [(s.text,s.no_speech_prob,s.tokens) for s in gen]==[('  ',.9,(1,2)),('quiet speech',.95,(1,2))]


def test_missing_options_fall_back():
    opts=options(); del opts['word_timestamps']
    assert recognition_windows(audio(),opts) is None
