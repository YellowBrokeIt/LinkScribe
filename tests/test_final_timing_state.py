"""An unused final-window state cannot discard earlier valid timing evidence."""
from copy import deepcopy
from types import SimpleNamespace

import numpy as np
import pytest

import app
import asr_timing as timing


@pytest.mark.parametrize('bad_window', [None, 0, 1])
@pytest.mark.parametrize('language,texts', [('en', (' First', ' Tail')), ('el', (' Πρώτο', ' Τέλος'))])
def test_fixed_timing_final_overrun_does_not_discard_earlier_words(monkeypatch, bad_window, language, texts):
    audio = np.zeros(2 * 16000, dtype=np.float32)
    seen = []
    raw = [dict(start=0.1, end=0.8, text=texts[0], tokens=[1], seek=0),
           dict(start=1.1, end=1.8, text=texts[1], tokens=[2], seek=100)]
    baseline = [{key: value.strip() if key == 'text' else value
                 for key, value in segment.items() if key in ('start', 'end', 'text')}
                for segment in raw]
    before = deepcopy((baseline, raw))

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
            return np.zeros((80, 201), dtype=np.float32)

    class Native:
        n_mels, is_multilingual = 80, True
        def align(self, encoded, start_sequence, tokens, frames, **kwargs):
            assert frames == 100 and kwargs == {'median_filter_width': 7}
            assert start_sequence == [101] and len(tokens[0]) == 1
            return [SimpleNamespace(alignments=[(0, 0)] + [(1, n) for n in range(1, 50)],
                                    text_token_probs=[.9])]

    class AdapterMethods:
        def transcribe(self, prepend_punctuations='', append_punctuations=''):
            pytest.fail('Recognition must not be repeated')
        def add_word_timestamps(adapter, groups, tokenizer, encoded, frames, prepend, append, state):
            item = groups[0][0]
            index = item['tokens'][0] - 1
            seen.append((index, state))
            adapter.model.align(encoded, tokenizer.sot_sequence, [item['tokens']], frames)
            end = 2.02 if bad_window == index else index + .9
            item.update(start=index + .05, end=end,
                        words=[dict(word=item['text'], start=index + .05, end=end)])
            adapter.alignment = [[dict(word=item['text'], tokens=item['tokens'])]]

    engine = SimpleNamespace(feature_extractor=Extractor(), model=Native(), hf_tokenizer=object(),
                             input_stride=2, frames_per_second=100, tokens_per_second=50,
                             encode=lambda features: object())
    monkeypatch.setattr(timing, '_runtime', lambda: (AdapterMethods, Tokenizer,
                        lambda array, length: array, lambda group: group[-1]['words'][-1]['end']))
    if bad_window == 0:
        # A bad state that WOULD feed another window must still fail closed.
        with pytest.raises(timing.TimingUnavailable, match='Invalid native timing state'):
            timing.align_fixed_segments(engine, audio, language, baseline, raw, bound=app._bounded_asr_interval)
        assert seen == [(0, 0.)]
    else:
        result = timing.align_fixed_segments(engine, audio, language, baseline, raw, bound=app._bounded_asr_interval)
        assert seen == [(0, 0.), (1, .9)]
        assert result.segments[0] == dict(start=.05, end=.9, text=texts[0].strip(),
                                          _words=[dict(word=texts[0], start=.05, end=.9)])
        if bad_window == 1:
            assert result.segments[1] == {**baseline[1], '_words': []}
            assert result.provenance['status'] == 'partial'
            assert result.provenance['word_timed_segments'] == 1
            assert result.provenance['original_timing_segments'] == 1
            assert len(result.warnings) == 2
        else:
            assert result.segments[1]['end'] == 1.9
            assert result.provenance['status'] == 'complete' and not result.warnings
    assert (baseline, raw) == before
