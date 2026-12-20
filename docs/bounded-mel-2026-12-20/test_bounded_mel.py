import numpy as np
import pytest
from bounded_mel import bounded_mel


class Reference:
    """Independent NumPy reference for centered STFT and global normalization."""
    n_fft, hop_length = 400, 160

    def __init__(self, bins=80):
        self.mel_filters = np.random.default_rng(42).random((bins, 201), dtype=np.float32)

    @staticmethod
    def stft(waveform, n_fft, hop, *, window, center=True, return_complex=True):
        if center:
            waveform = np.pad(waveform, n_fft // 2, mode='reflect')
        frames = np.lib.stride_tricks.sliding_window_view(waveform, n_fft)[::hop]
        return np.fft.rfft(frames * window, axis=-1).T

    def __call__(self, waveform, padding=160):
        waveform = np.pad(waveform, (0, padding))
        window = np.hanning(401)[:-1].astype(np.float32)
        spectrum = self.stft(waveform, 400, 160, window=window).astype(np.complex64)
        log = np.log10(np.clip(self.mel_filters @ (np.abs(spectrum[:, :-1]) ** 2), 1e-10, None))
        return (np.maximum(log, log.max() - 8.0) + 4.0) / 4.0


@pytest.mark.parametrize('length,padding,block', [(203, 0, 1), (399, 0, 1), (400, 1, 1),
    (1601, 0, 3), (16001, 160, 7), (32003, 1, 17), (16000, 480000, 113),
    (123457, 200, 4096), (160001, 0, 13)])
@pytest.mark.parametrize('bins', [80, 128])
def test_parity_and_input_unchanged(length, padding, block, bins):
    source = np.random.default_rng(17).normal(0, .1, length).astype(np.float32)
    source[:length // 3] *= 1e-5
    original = source.copy()
    model = Reference(bins)
    expected = model(source, padding=padding)
    actual = bounded_mel(model, source, padding, block_frames=block)
    assert actual.shape == expected.shape and actual.dtype == expected.dtype
    np.testing.assert_allclose(actual, expected, rtol=0, atol=2e-6)
    np.testing.assert_array_equal(source, original)


def test_silence_and_global_floor():
    model = Reference()
    source = np.zeros(48000, dtype=np.float32)
    source[10000:11000] = .9
    np.testing.assert_allclose(bounded_mel(model, source, 0, block_frames=7), model(source, 0), rtol=0, atol=2e-6)
    source.fill(0)
    np.testing.assert_array_equal(bounded_mel(model, source, 0, block_frames=7), model(source, 0))


@pytest.mark.parametrize('block', [0, -1, 8193, True, 1.5])
def test_invalid_block(block):
    with pytest.raises(ValueError):
        bounded_mel(Reference(), np.ones(1600, dtype=np.float32), block_frames=block)


def test_native_extractor_if_available():
    feature = pytest.importorskip('faster_whisper.feature_extractor')
    for bins in (80, 128):
        model = feature.FeatureExtractor(feature_size=bins)
        source = np.random.default_rng(31).normal(0, .1, 16000 * 10 + 3).astype(np.float32)
        source[:40000] *= 1e-6
        for padding in (0, 1, 160, 480000):
            expected = model(source, padding=padding)
            actual = bounded_mel(model, source, padding, block_frames=113)
            np.testing.assert_allclose(actual, expected, rtol=0, atol=2e-6)
