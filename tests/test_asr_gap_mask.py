import hashlib

import numpy as np
import pytest

from qa_asr_gap_mask import FRAME, mask_edges, observed_native


def test_noise_edges_and_interior_unchanged():
    audio = np.full(100 * FRAME + 17, 0.00049, dtype=np.float32)
    audio[20 * FRAME:80 * FRAME + 17] = 0.02
    audio[40 * FRAME:50 * FRAME] = 0.00049
    before = audio.copy()
    masked, spans = mask_edges(audio)
    assert spans == [(0, 20 * FRAME), (80 * FRAME + 17, len(audio))]
    assert np.array_equal(audio, before)
    assert np.array_equal(masked[20 * FRAME:80 * FRAME + 17], before[20 * FRAME:80 * FRAME + 17])
    assert not masked[:20 * FRAME].any() and not masked[80 * FRAME + 17:].any()
    assert len(masked) == len(audio)


def test_short_or_louder_edges_are_preserved():
    audio = np.full(70 * FRAME, 0.01, dtype=np.float32)
    audio[:9 * FRAME] = 0.00049
    audio[-20 * FRAME:] = 0.0007
    masked, spans = mask_edges(audio)
    assert spans == [] and np.array_equal(audio, masked)


def test_edge_cap_and_overlap():
    audio = np.full(120 * FRAME, 0.00049, dtype=np.float32)
    masked, spans = mask_edges(audio)
    assert spans == [(0, 50 * FRAME), (70 * FRAME, 120 * FRAME)]
    assert np.array_equal(masked[50 * FRAME:70 * FRAME], audio[50 * FRAME:70 * FRAME])
    masked, spans = mask_edges(audio[:20 * FRAME])
    assert spans == [(0, 20 * FRAME)] and not masked.any()


@pytest.mark.parametrize('audio', [np.array([]), np.ones((3, 2)), np.array([np.nan])])
def test_invalid_audio(audio):
    with pytest.raises(ValueError):
        mask_edges(audio)


def test_native_binding():
    audio = np.r_[np.full(15 * FRAME, 0.00049), np.ones(30 * FRAME)].astype(np.float32)
    evidence = []
    def native(data, **kwargs):
        assert len(data) == len(audio) and not data[:15 * FRAME].any()
        assert kwargs == {'language': 'el'}
        return 'original result'
    assert observed_native(native, evidence)(audio, language='el') == 'original result'
    assert evidence[0]['input_sha256'] == hashlib.sha256(audio.tobytes()).hexdigest()
    assert evidence[0]['input_sha256'] != evidence[0]['masked_sha256']
