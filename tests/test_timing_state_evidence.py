"""Do not propagate an intermediate timing state derived from rejected words."""
from copy import deepcopy
from types import SimpleNamespace

import numpy as np
import pytest

import asr_timing as timing


def bound(start, end, duration):
    if not (timing._finite(start) and timing._finite(end) and 0 <= start < end <= duration):
        raise ValueError('invalid interval')
    return float(start), float(end)


def get_end(segments):
    # Retained faster-whisper 1.2.1 get_end contract.
    return next((w['end'] for s in reversed(segments) for w in reversed(s['words'])),
                segments[-1]['end'] if segments else None)


@pytest.mark.parametrize('language,texts', [('en', (' First', ' Second', ' Third')),
                                            ('el', (' Πρώτο', ' Δεύτερο', ' Τρίτο'))])
@pytest.mark.parametrize('bad_window,defect', [(0,'wrong-text'), (1,'inverted-word'),
                                             (1,'outside-segment'), (0,'changed-no-words'),
                                             (0,'unchanged-no-words'), (None,None),
                                             (2,'wrong-text')])
def test_state_must_come_from_admitted_evidence(monkeypatch, language, texts, bad_window, defect):
    audio = np.zeros(3 * 16000, dtype=np.float32)
    raw = [dict(start=i+.1, end=i+.8, text=text, tokens=[i+1], seek=i*100)
           for i,text in enumerate(texts)]
    baseline = [dict(start=s['start'], end=s['end'], text=s['text'].strip()) for s in raw]
    before = deepcopy((baseline,raw))
    seen = []

    class Tokenizer:
        eot = 100
        sot_sequence = [101]
        def __init__(self, _tokenizer, _multilingual, *, task, language):
            assert task == 'transcribe'
        def decode(self, tokens):
            return ''.join(texts[token-1] for token in tokens)

    class Extractor:
        hop_length, sampling_rate, nb_max_frames, time_per_frame = 160, 16000, 100, .01
        def __call__(self, samples):
            assert samples is audio
            return np.zeros((80,301), dtype=np.float32)

    class Native:
        n_mels, is_multilingual = 80, True
        def align(self, encoded, start_sequence, tokens, frames, **kwargs):
            assert frames == 100 and kwargs == {'median_filter_width': 7}
            assert start_sequence == [101] and len(tokens[0]) == 1
            return [SimpleNamespace(alignments=[(0,0)]+[(1,n) for n in range(1,50)],
                                    text_token_probs=[.9])]

    class Methods:
        def transcribe(self, prepend_punctuations='', append_punctuations=''):
            pytest.fail('Recognition must not be repeated')
        def add_word_timestamps(adapter, groups, tokenizer, encoded, frames, prepend, append, state):
            item = groups[0][0]
            index = item['tokens'][0]-1
            seen.append((index,state))
            adapter.model.align(encoded, tokenizer.sot_sequence, [item['tokens']], frames)
            item.update(start=index+.05,end=index+.9,
                        words=[dict(word=item['text'],start=index+.05,end=index+.9)])
            adapter.alignment = [[dict(word=item['text'],tokens=item['tokens'])]]
            if index == bad_window:
                if defect == 'wrong-text':
                    item['words'][0]['word'] = ' unrelated'
                elif defect == 'inverted-word':
                    item['words'][0]['start'] = index+.95
                elif defect == 'outside-segment':
                    item['end'] = index+.5
                elif defect == 'changed-no-words':
                    item['words'] = []
                elif defect == 'unchanged-no-words':
                    item.update(start=baseline[index]['start'],end=baseline[index]['end'],words=[])

    engine = SimpleNamespace(feature_extractor=Extractor(),model=Native(),hf_tokenizer=object(),
                             input_stride=2,frames_per_second=100,tokens_per_second=50,
                             encode=lambda features: object())
    monkeypatch.setattr(timing,'_runtime',lambda:(Methods,Tokenizer,lambda array,length:array,get_end))
    if bad_window in (0,1) and defect != 'unchanged-no-words':
        with pytest.raises(timing.TimingUnavailable,match='Invalid native timing state'):
            timing.align_fixed_segments(engine,audio,language,baseline,raw,bound=bound)
        assert len(seen) == bad_window+1
    else:
        result=timing.align_fixed_segments(engine,audio,language,baseline,raw,bound=bound)
        assert seen == [(0,0.),(1,.8 if defect=='unchanged-no-words' else .9),(2,1.9)]
        assert [s['text'] for s in result.segments] == [s['text'] for s in baseline]
        if bad_window is not None:
            assert result.segments[bad_window] == {**baseline[bad_window], '_words':[]}
            assert result.provenance['status']=='partial'
        else:
            assert result.provenance['status']=='complete' and not result.warnings
    assert (baseline,raw)==before
