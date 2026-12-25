"""Vectorized block scan parity, including actual retained native audio."""
import hashlib
import json
from pathlib import Path

import numpy as np
import pytest

import asr_coverage_review as review


def reference(audio):
    """Independent scalar frame state machine, including the partial tail."""
    islands, start, last = [], None, None
    for pos in range(0, len(audio), review.FRAME):
        frame = audio[pos:pos + review.FRAME]
        if not np.isfinite(frame).all():
            return None
        if not frame.any():
            continue
        index = pos // review.FRAME
        if last is None or index - last - 1 >= review.MIN_PAUSE:
            if last is not None:
                islands.append((start * review.FRAME, (last + 1) * review.FRAME))
            start = index
        last = index
    if last is not None:
        islands.append((start * review.FRAME, min(len(audio), (last + 1) * review.FRAME)))
    return islands


@pytest.mark.parametrize('block', [1, 7, 31, 1500])
@pytest.mark.parametrize('tail', [0, 1, 319])
def test_island_scan_boundary_parity(monkeypatch, block, tail):
    monkeypatch.setattr(review, 'SCAN_FRAMES', block)
    rng = np.random.default_rng(42)
    flags = np.zeros(1570, dtype=bool)
    for first, length in [(0, 2), (31, 4), (65, 1), (96, 7), (1490, 12), (1532, 1), (1569, 1)]:
        flags[first:first+length] = True
    flags |= rng.random(len(flags)) < 0.02
    audio = np.zeros(len(flags) * review.FRAME + tail, np.float32)
    audio[np.flatnonzero(flags) * review.FRAME] = -0.01
    if tail:
        audio[-1] = 0.01
    assert review._islands(audio) == reference(audio)
    if tail:
        audio[-1] = 0.0
        assert review._islands(audio) == reference(audio)
    audio[-1] = np.nan
    assert review._islands(audio) is None


def test_actual_retained_english_greek_audio_scan():
    root = Path(__file__).resolve().parents[1] / 'docs/large-v3-hosted-results-2026-11-28/artifact'
    report = json.loads((root / 'recognizer-report.json').read_text(encoding='utf-8'))
    assert len(report['cases']) == 8
    for case in report['cases']:
        audio = np.load(root / 'inputs' / (case['id'] + '.npy'), allow_pickle=False)
        assert hashlib.sha256(audio.tobytes()).hexdigest() == case['pcm_sha256']
        assert review._islands(audio) == reference(audio)
