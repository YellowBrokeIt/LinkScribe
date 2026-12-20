"""Diagnostic only: remove very low-level noise at physical slice edges."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

RATE = 16000
FRAME = RATE // 50
MIN_FRAMES = 10
MAX_FRAMES = 50
PEAK_LIMIT = 0.0006


def mask_edges(audio):
    """Zero only sustained quiet edge frames; retain length and all interior PCM."""
    if audio.ndim != 1 or not len(audio) or not np.isfinite(audio).all():
        raise ValueError('Expected finite mono PCM')
    n = len(audio)
    frames = min(n // FRAME, MAX_FRAMES)
    spans = []
    for reverse in (False, True):
        edge = audio[::-1] if reverse else audio
        quiet = np.max(np.abs(edge[:frames * FRAME].reshape(frames, FRAME)), axis=1) <= PEAK_LIMIT
        count = next((i for i, ok in enumerate(quiet) if not ok), frames)
        if count >= MIN_FRAMES:
            width = count * FRAME
            spans.append((n - width, n) if reverse else (0, width))
    if len(spans) == 2 and spans[0][1] >= spans[1][0]:
        spans = [(0, n)]
    result = audio.copy()
    for a, b in spans:
        result[a:b] = 0
    return result, spans


def observed_native(native, evidence):
    def call(audio, **kwargs):
        masked, spans = mask_edges(audio)
        evidence.append({'samples': len(audio), 'masked_spans': spans,
                         'input_sha256': hashlib.sha256(audio.tobytes()).hexdigest(),
                         'masked_sha256': hashlib.sha256(masked.tobytes()).hexdigest()})
        return native(masked, **kwargs)
    return call


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('output', type=Path)
    args = p.parse_args()
    import qa_asr_physical as qa
    from qa_asr_noise_gaps import partition
    qa.partition = partition
    original_split = qa.split_native
    evidence = []

    def split(native, audio, kwargs, events, bound, digest):
        return original_split(observed_native(native, evidence), audio, kwargs, events, bound, digest)

    qa.split_native = split
    args.output.mkdir(parents=True, exist_ok=False)
    try:
        qa.run(args.work, args.output, 'physical', 'large-v3')
    finally:
        (args.output / 'mask-evidence.json').write_text(json.dumps(evidence, indent=2), encoding='utf-8')
    report = json.loads((args.output / 'physical.json').read_text(encoding='utf-8'))
    assert all('error' in report['controls'][name] for name in ('silence', 'noise'))
    windows = [w for case in [*report['cases'].values(), *report['controls'].values()]
               for w in case['native_windows']]
    assert len(windows) == len(evidence)
    for window, record in zip(windows, evidence):
        assert window['sha256'] == record['input_sha256']
        assert window['end_sample'] - window['start_sample'] == record['samples']


if __name__ == '__main__':
    main()
