"""Conflicting word intervals in one encoder window cannot seed the next."""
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
@pytest.mark.parametrize('case', ['overlap', 'fallback-overlap', 'clean', 'earlier-invalid',
                                  'final-overlap'])
def test_intermediate_state_uses_window_conflict_resolution(monkeypatch, language, texts, case):
    audio = np.zeros(2 * 16000, dtype=np.float32)
    if case == 'final-overlap':
        intervals = [(0.1, 0.8), (1.1, 1.4), (1.5, 1.8)]
        seeks = [0, 100, 100]
    else:
        intervals = [(0.1, 0.4), (0.5, 0.8), (1.1, 1.8)]
        seeks = [0, 0, 100]
    raw = [dict(start=start, end=end, text=texts[i], tokens=[i+1], seek=seeks[i])
           for i, (start, end) in enumerate(intervals)]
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
            return np.zeros((80, 201), dtype=np.float32)

    class Native:
        n_mels, is_multilingual = 80, True
        def align(self, encoded, start_sequence, tokens, frames, **kwargs):
            assert frames == 100 and kwargs == {'median_filter_width': 7}
            assert start_sequence == [101]
            count = len(tokens[0])
            return [SimpleNamespace(alignments=[(0, 0)] + [(n, n) for n in range(1, count+1)]
                                    + [(count, n) for n in range(count+1, 50)],
                                    text_token_probs=[.9] * count)]

    class Methods:
        def transcribe(self, prepend_punctuations='', append_punctuations=''):
            pytest.fail('Recognition must not be repeated')
        def add_word_timestamps(adapter, groups, tokenizer, encoded, frames, prepend, append, state):
            group = groups[0]
            tokens = [token for item in group for token in item['tokens']]
            seen.append((tokens, state))
            adapter.model.align(encoded, tokenizer.sot_sequence, [tokens], frames)
            for item in group:
                i = item['tokens'][0]-1
                start, end = intervals[i]
                if case == 'overlap' and i == 0:
                    end = .6
                elif case == 'fallback-overlap' and i == 1:
                    start = .3
                elif case == 'final-overlap' and i == 1:
                    end = 1.6
                item.update(start=start, end=end,
                            words=[dict(word=item['text'], start=start, end=end)])
                if case in ('fallback-overlap', 'earlier-invalid') and i == 0:
                    item['words'][0]['word'] = ' unrelated'
            adapter.alignment = [[dict(word=item['text'], tokens=item['tokens']) for item in group]]

    def get_end(group):
        return next((w['end'] for s in reversed(group) for w in reversed(s['words'])), group[-1]['end'])

    engine = SimpleNamespace(feature_extractor=Extractor(), model=Native(), hf_tokenizer=object(),
                             input_stride=2, frames_per_second=100, tokens_per_second=50,
                             encode=lambda features: object())
    monkeypatch.setattr(timing, '_runtime', lambda: (Methods, Tokenizer, lambda a, length: a, get_end))
    if case in ('overlap', 'fallback-overlap'):
        with pytest.raises(timing.TimingUnavailable, match='Invalid native timing state'):
            timing.align_fixed_segments(engine, audio, language, baseline, raw, bound=bound)
        assert seen == [([1, 2], 0.)]
    else:
        result = timing.align_fixed_segments(engine, audio, language, baseline, raw, bound=bound)
        assert [s['text'] for s in result.segments] == [s['text'] for s in baseline]
        if case == 'final-overlap':
            assert seen == [([1], 0.), ([2, 3], .8)]
            assert result.segments[0]['_words']
            assert result.segments[1:] == [{**s, '_words': []} for s in baseline[1:]]
            assert result.provenance['status'] == 'partial'
        else:
            assert seen == [([1, 2], 0.), ([3], .8)]
            assert result.segments[1]['_words'] and result.segments[2]['_words']
            if case == 'earlier-invalid':
                assert not result.segments[0]['_words'] and result.provenance['status'] == 'partial'
            else:
                assert result.provenance['status'] == 'complete'
    assert (baseline, raw) == before
