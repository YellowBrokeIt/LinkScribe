"""An invalid intermediate encoder-window state must not drive later timing."""
from copy import deepcopy
from types import SimpleNamespace

import numpy as np
import pytest

import asr_timing as timing


def bound(start, end, duration):
    if not (timing._finite(start) and timing._finite(end) and 0 <= start < end <= duration):
        raise ValueError('invalid interval')
    return float(start), float(end)


@pytest.mark.parametrize('language,texts', [('en', (' First', ' Second', ' Third')),
                                            ('el', (' Πρώτο', ' Δεύτερο', ' Τρίτο'))])
@pytest.mark.parametrize('bad_window,bad_end', [(0, 1.2), (1, .9), (1, 2.2),
                                                (None, None), (2, 3.2)],
                         ids=['first-overrun', 'second-before-window', 'second-overrun',
                              'valid', 'last-overrun'])
def test_intermediate_state_must_belong_to_its_own_encoder_window(monkeypatch, language, texts,
                                                                 bad_window, bad_end):
    audio = np.zeros(4 * 16000, dtype=np.float32)
    raw = [dict(start=i + .1, end=i + .8, text=text, tokens=[i+1], seek=i*100)
           for i, text in enumerate(texts)]
    baseline = [dict(start=s['start'], end=s['end'], text=s['text'].strip()) for s in raw]
    before = deepcopy((baseline, raw))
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
            return np.zeros((80, 401), dtype=np.float32)

    class Native:
        n_mels, is_multilingual = 80, True
        def align(self, encoded, start_sequence, tokens, frames, **kwargs):
            assert frames == 100 and kwargs == {'median_filter_width': 7}
            assert start_sequence == [101] and len(tokens[0]) == 1
            return [SimpleNamespace(alignments=[(0, 0)] + [(1, n) for n in range(1, 50)],
                                    text_token_probs=[.9])]

    class Methods:
        def transcribe(self, prepend_punctuations='', append_punctuations=''):
            pytest.fail('Recognition must not be repeated')
        def add_word_timestamps(adapter, groups, tokenizer, encoded, frames, prepend, append, state):
            item = groups[0][0]
            index = item['tokens'][0] - 1
            seen.append((index, state))
            adapter.model.align(encoded, tokenizer.sot_sequence, [item['tokens']], frames)
            end = bad_end if bad_window == index else index + .9
            start = min(index + .05, end - .05)
            item.update(start=start, end=end, words=[dict(word=item['text'], start=start, end=end)])
            adapter.alignment = [[dict(word=item['text'], tokens=item['tokens'])]]

    engine = SimpleNamespace(feature_extractor=Extractor(), model=Native(), hf_tokenizer=object(),
                             input_stride=2, frames_per_second=100, tokens_per_second=50,
                             encode=lambda features: object())
    monkeypatch.setattr(timing, '_runtime', lambda: (Methods, Tokenizer, lambda array, length: array,
                                                    lambda group: group[-1]['words'][-1]['end']))
    if bad_window in (0, 1):
        with pytest.raises(timing.TimingUnavailable, match='Invalid native timing state'):
            timing.align_fixed_segments(engine, audio, language, baseline, raw, bound=bound)
        assert len(seen) == bad_window + 1
    else:
        result = timing.align_fixed_segments(engine, audio, language, baseline, raw, bound=bound)
        assert seen == [(0, 0.), (1, .9), (2, 1.9)]
        assert [s['text'] for s in result.segments] == [s['text'] for s in baseline]
        assert all(result.segments[i]['_words'] for i in (0, 1))
        if bad_window == 2:
            assert result.segments[2] == {**baseline[2], '_words': []}
            assert result.provenance['status'] == 'partial'
            assert len(result.warnings) == 2
        else:
            assert result.provenance['status'] == 'complete' and not result.warnings
    assert (baseline, raw) == before
