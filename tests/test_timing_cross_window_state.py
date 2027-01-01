"""No saved timing may depend on word evidence rejected by final projection."""
from copy import deepcopy
from types import SimpleNamespace

import numpy as np
import pytest

import asr_timing as timing


@pytest.mark.parametrize('language,texts', [('en', (' First', ' Second', ' Third')),
                                            ('el', (' Πρώτο', ' Δεύτερο', ' Τρίτο'))])
@pytest.mark.parametrize('case', ['overlap', 'fallback-overlap', 'chain-overlap',
                                  'clean', 'final-invalid', 'no-word-state'])
def test_final_projection_rechecks_consumed_state(monkeypatch, language, texts, case):
    audio = np.zeros(2 * 16000, dtype=np.float32)
    intervals = [(0.2, 0.6), (0.75, 1.1), (1.25, 1.7)]
    raw = [dict(start=start, end=end, text=texts[i], tokens=[i+1], seek=i*50)
           for i, (start, end) in enumerate(intervals)]
    baseline = [dict(start=s['start'], end=s['end'], text=s['text'].strip()) for s in raw]
    before = deepcopy((baseline, raw))
    seen = []

    def bound(start, end, duration):
        if not (timing._finite(start) and timing._finite(end) and 0 <= start < end <= duration):
            raise ValueError('invalid interval')
        return float(start), float(end)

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

    class Methods:
        def transcribe(self, prepend_punctuations='', append_punctuations=''):
            pytest.fail('Recognition must not be repeated')
        def add_word_timestamps(adapter, groups, tokenizer, encoded, frames, prepend, append, state):
            item = groups[0][0]
            i = item['tokens'][0]-1
            seen.append(state)
            adapter.model.align(encoded, tokenizer.sot_sequence, [item['tokens']], frames)
            start, end = intervals[i]
            if case == 'overlap' and i == 1:
                start = .55
            if case == 'fallback-overlap' and i == 0:
                end = .85
            if case == 'chain-overlap' and i == 1:
                start, end = .65, 1.4
            if case == 'chain-overlap' and i == 0:
                end = .7
            if case == 'chain-overlap' and i == 2:
                start = 1.3
            if case == 'no-word-state' and i == 1:
                start = .55
            item.update(start=start, end=end,
                        words=[dict(word=item['text'], start=start, end=end)])
            if (case == 'fallback-overlap' and i == 2) or (case == 'final-invalid' and i == 2):
                item['words'][0]['word'] = ' unrelated'
            if case == 'fallback-overlap' and i == 1:
                # Locally admitted in this window; its adjustment moves it
                # away from the earlier word until final window conflict.
                item.update(start=.9, end=1.35,
                            words=[dict(word=item['text'], start=.9, end=1.35)])
            if case == 'no-word-state' and i == 0:
                item['words'] = []
            adapter.alignment = [[dict(word=item['text'], tokens=item['tokens'])]]

    def get_end(group):
        return next((w['end'] for s in reversed(group) for w in reversed(s['words'])), group[-1]['end'])

    engine = SimpleNamespace(feature_extractor=Extractor(), model=Native(), hf_tokenizer=object(),
                             input_stride=2, frames_per_second=100, tokens_per_second=50,
                             encode=lambda features: object())
    monkeypatch.setattr(timing, '_runtime', lambda: (Methods, Tokenizer, lambda a, length: a, get_end))
    if case in ('overlap', 'fallback-overlap', 'chain-overlap'):
        with pytest.raises(timing.TimingUnavailable, match='Invalid native timing state'):
            timing.align_fixed_segments(engine, audio, language, baseline, raw, bound=bound)
        assert len(seen) == 3
    else:
        # A baseline-only predecessor remains trustworthy, but the next
        # word owner can still be invalidated by that baseline interval.
        if case == 'no-word-state':
            with pytest.raises(timing.TimingUnavailable, match='Invalid native timing state'):
                timing.align_fixed_segments(engine, audio, language, baseline, raw, bound=bound)
        else:
            result = timing.align_fixed_segments(engine, audio, language, baseline, raw, bound=bound)
            assert [s['text'] for s in result.segments] == [s['text'] for s in baseline]
            assert result.segments[:2] == [{**s, '_words': [dict(word=texts[i], start=s['start'], end=s['end'])]}
                                           for i, s in enumerate(baseline[:2])]
            assert result.provenance['status'] == ('partial' if case == 'final-invalid' else 'complete')
        assert seen == [0., .6, 1.1]
    assert (baseline, raw) == before
