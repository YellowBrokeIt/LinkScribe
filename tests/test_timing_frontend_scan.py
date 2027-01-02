"""Exercise the fixed-text adapter's feature validation without a native model."""
from copy import deepcopy
from types import SimpleNamespace

import numpy as np
import pytest

import asr_timing as timing


@pytest.mark.parametrize('layout', ['C', 'F', 'strided'])
@pytest.mark.parametrize('bad', [None, float('nan'), float('inf'), -float('inf')])
def test_full_frontend_is_checked_in_bounded_blocks(monkeypatch, layout, bad):
    n_frames = 9001
    audio = np.zeros((n_frames - 1) * 160, dtype=np.float32)
    if layout == 'strided':
        features = np.zeros((80, n_frames * 2), dtype=np.float32)[:, ::2]
    else:
        features = np.zeros((80, n_frames), dtype=np.float32, order=layout)
    if bad is not None:
        features[-1, -1] = bad
    baseline = [{'start': .1, 'end': .8, 'text': 'Πρώτο.'}]
    raw = [{**baseline[0], 'text': ' Πρώτο.', 'tokens': [1], 'seek': 0}]
    original = deepcopy((baseline, raw))
    inspected, encoded = [], []
    isfinite = np.isfinite

    def observe(value):
        if isinstance(value, np.ndarray) and value.ndim == 2:
            inspected.append(value.shape)
        return isfinite(value)

    monkeypatch.setattr(np, 'isfinite', observe)

    class Extractor:
        hop_length, sampling_rate, nb_max_frames, time_per_frame = 160, 16000, 3000, .01
        def __call__(self, value):
            assert value is audio
            return features

    class Tokenizer:
        eot, sot_sequence = 100, [101]
        def __init__(self, *args, **kwargs):
            pass
        def decode(self, tokens):
            assert tokens == [1]
            return raw[0]['text']

    class Native:
        n_mels, is_multilingual = 80, True
        def align(self, value, start_sequence, tokens, frames, **kwargs):
            return [SimpleNamespace(alignments=[(0, 0)] + [(1, n) for n in range(1, frames // 2)],
                                    text_token_probs=[.9])]

    class Methods:
        def transcribe(self, prepend_punctuations='', append_punctuations=''):
            pytest.fail('must not repeat recognition')
        def add_word_timestamps(adapter, groups, tokenizer, value, frames, prepend, append, state):
            adapter.model.align(value, tokenizer.sot_sequence, [[1]], frames)
            item = groups[0][0]
            item['words'] = [{'start': .1, 'end': .8, 'word': item['text']}]
            adapter.alignment = [[dict(word=item['text'], tokens=[1])]]

    def encode(value):
        encoded.append(value.shape)
        return object()

    engine = SimpleNamespace(feature_extractor=Extractor(), model=Native(), hf_tokenizer=object(),
                             input_stride=2, frames_per_second=100, tokens_per_second=50, encode=encode)
    monkeypatch.setattr(timing, '_runtime', lambda: (Methods, Tokenizer,
                        lambda array, length: array, lambda group: group[-1]['end']))
    if bad is not None:
        with pytest.raises(timing.TimingUnavailable, match='Incomplete or invalid full frontend'):
            timing.align_fixed_segments(engine, audio, 'el', baseline, raw, bound=lambda s, e, d: (s, e))
        assert encoded == []
    else:
        result = timing.align_fixed_segments(engine, audio, 'el', baseline, raw, bound=lambda s, e, d: (s, e))
        assert result.segments == [{**baseline[0], '_words': [{'start': .1, 'end': .8, 'word': ' Πρώτο.'}]}]
        assert result.provenance['status'] == 'complete' and not result.warnings
        assert encoded == [(80, 3000)]
    assert (baseline, raw) == original
    assert sum(cols for rows, cols in inspected) == n_frames
    assert all(rows == 80 and 0 < cols <= 4096 for rows, cols in inspected)
