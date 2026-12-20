"""Exercise the candidate's actual app frontend boundary without model weights."""
import importlib.metadata
import sys
from types import SimpleNamespace

import numpy as np
import pytest
import app


class FakeExtractor:
    n_fft, hop_length, sampling_rate = 400, 160, 16000
    nb_max_frames = 3000
    mel_filters = np.ones((80, 201), dtype=np.float32)

    def __init__(self):
        self.calls = []

    def __call__(self, waveform, padding=160, chunk_length=None):
        self.calls.append((waveform, padding, chunk_length))
        return 'original'


@pytest.fixture
def engine(monkeypatch):
    monkeypatch.setattr(importlib.metadata, 'version', lambda _: '1.2.1')
    monkeypatch.setitem(sys.modules, 'faster_whisper.feature_extractor', SimpleNamespace(FeatureExtractor=FakeExtractor))
    return SimpleNamespace(feature_extractor=FakeExtractor())


def test_guarded_install_and_delegation(engine, monkeypatch):
    base = engine.feature_extractor
    assert app._with_bounded_whisper_frontend(engine) is engine
    wrapper = engine.feature_extractor
    assert isinstance(wrapper, app._BoundedWhisperFrontend)
    assert wrapper.hop_length == 160 and wrapper.nb_max_frames == 3000
    monkeypatch.setattr(app, '_BOUNDED_MEL_MIN_SAMPLES', 1000)
    short = np.ones(999, dtype=np.float32)
    assert wrapper(short) == 'original' and base.calls[-1][0] is short
    long = np.ones(1000, dtype=np.float32)
    assert wrapper(long, chunk_length=60) == 'original' and base.calls[-1][2] == 60
    assert wrapper(long.astype(np.float64)) == 'original'
    calls = []
    monkeypatch.setattr(app, '_bounded_whisper_mel', lambda e, a, p: calls.append((e, a, p)) or 'bounded')
    assert wrapper(long, padding=1) == 'bounded'
    assert len(calls) == 1 and calls[0][0] is base and calls[0][1] is long and calls[0][2] == 1
    assert len(base.calls) == 3
    assert app._with_bounded_whisper_frontend(engine).feature_extractor is wrapper


@pytest.mark.parametrize('bad', ['version', 'hop', 'bins', 'rate', 'subclass'])
def test_unsupported_runtime_preserves_native_engine(engine, monkeypatch, bad):
    base = engine.feature_extractor
    if bad == 'version':
        monkeypatch.setattr(importlib.metadata, 'version', lambda _: '1.3.0')
    elif bad == 'hop':
        base.hop_length = 200
    elif bad == 'bins':
        base.mel_filters = np.ones((64, 201), dtype=np.float32)
    elif bad == 'rate':
        base.sampling_rate = 8000
    else:
        base = engine.feature_extractor = type('Other', (FakeExtractor,), {})()
    assert app._with_bounded_whisper_frontend(engine).feature_extractor is base


def test_native_production_adapter_matches_actual_features(monkeypatch):
    feature = pytest.importorskip('faster_whisper.feature_extractor')
    if importlib.metadata.version('faster-whisper') != '1.2.1':
        pytest.skip('Unreviewed native runtime')
    monkeypatch.setattr(app, '_BOUNDED_MEL_MIN_SAMPLES', 1000)
    source = np.random.default_rng(42).standard_normal(320003, dtype=np.float32) * .1
    source[:100000] *= 1e-5
    original = source.copy()
    for bins in (80, 128):
        base = feature.FeatureExtractor(feature_size=bins)
        engine = SimpleNamespace(feature_extractor=base)
        wrapper = app._with_bounded_whisper_frontend(engine).feature_extractor
        assert isinstance(wrapper, app._BoundedWhisperFrontend)
        for padding in (0, 1, 160, 480000):
            np.testing.assert_allclose(wrapper(source, padding), base(source, padding), rtol=0, atol=2e-6)
        np.testing.assert_array_equal(source, original)


def test_production_block_grid_and_global_floor(monkeypatch):
    monkeypatch.setattr(app, '_BOUNDED_MEL_MIN_SAMPLES', 1000)

    class Reference(FakeExtractor):
        def stft(self, waveform, n_fft, hop, *, window, center=True, return_complex=True):
            if center:
                waveform = np.pad(waveform, n_fft // 2, mode='reflect')
            frames = np.lib.stride_tricks.sliding_window_view(waveform, n_fft)[::hop]
            return np.fft.rfft(frames * window, axis=-1).T

    base = Reference()
    source = np.zeros(16000 * 2 + 3, dtype=np.float32)
    source[10000:11000] = .9
    source[30000:31000] = 1e-5
    for padding in (0, 1, 160, 480000):
        padded = np.pad(source, (0, padding))
        spectrum = base.stft(padded, 400, 160, window=np.hanning(401)[:-1].astype(np.float32)).astype(np.complex64)
        log = np.log10(np.clip(base.mel_filters @ (np.abs(spectrum[:, :-1]) ** 2), 1e-10, None))
        expected = (np.maximum(log, log.max() - 8.0) + 4.0) / 4.0
        actual = app._bounded_whisper_mel(base, source, padding, block_frames=13)
        np.testing.assert_allclose(actual, expected, rtol=0, atol=2e-6)
