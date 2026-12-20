"""Isolated ASR comparison: retain PCM while finding pauses above a noise floor."""
import argparse
import hashlib
import json
from pathlib import Path
import wave

import numpy as np

RATE = 16000
FRAME = RATE // 50
MIN_GAP = RATE * 3 // 5
MIN_WINDOW = 3 * RATE
MAX_WINDOW = 30 * RATE


def partition(audio):
    if audio.ndim != 1 or not len(audio) or not np.isfinite(audio).all():
        raise ValueError('Expected finite mono PCM')
    n = len(audio)
    frames = n // FRAME
    # Peak amplitude is deliberately conservative; brief speech peaks survive.
    peaks = np.max(np.abs(audio[:frames * FRAME].reshape(frames, FRAME)), axis=1)
    floor = float(np.quantile(peaks, .20)) if frames else 0.0
    threshold = min(.003, floor * 1.8)
    quiet = peaks <= threshold
    changes = (np.flatnonzero(np.diff(np.r_[False, quiet, False])) * FRAME).tolist()
    candidates = [(a + b) // 2 for a, b in zip(changes[::2], changes[1::2])
                  if b - a >= MIN_GAP]
    edges = [0]
    for target in [*candidates, n]:
        if target != n and (target - edges[-1] < MIN_WINDOW or n - target < MIN_WINDOW):
            continue
        while target - edges[-1] > MAX_WINDOW:
            edges.append(edges[-1] + MAX_WINDOW)
        if target > edges[-1]:
            edges.append(target)
    return list(zip(edges, edges[1:]))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def prepare(source, target):
    """Derived exposed regression only: same speech plus deterministic nonzero noise."""
    target.mkdir(parents=True, exist_ok=False)
    inputs = json.loads((source / 'inputs.json').read_text(encoding='utf-8'))
    for lang, spec in sorted(inputs.items()):
        wav = source / (lang + '.wav')
        assert digest(wav.read_bytes()) == spec['sha256']
        with wave.open(str(wav), 'rb') as reader:
            assert (reader.getnchannels(), reader.getsampwidth(), reader.getframerate()) == (1, 2, RATE)
            pcm = np.frombuffer(reader.readframes(reader.getnframes()), dtype='<i2')
        assert len(pcm) == spec['samples']
        rng = np.random.default_rng(907)
        noise = rng.choice(np.array([-16, 16], dtype=np.int32), size=len(pcm))
        mixed = np.clip(pcm.astype(np.int32) + noise, -32768, 32767).astype('<i2')
        output = target / wav.name
        with wave.open(str(output), 'wb') as writer:
            writer.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
            writer.writeframes(mixed.tobytes())
        if 'clips' in spec:
            spec['parent_clips'] = spec.pop('clips')
        spec.update(parent_sha256=spec['sha256'], sha256=digest(output.read_bytes()),
                    decoded_sha256=digest((mixed.astype(np.float32) / 32768).tobytes()),
                    noise={'seed': 907, 'amplitude_pcm': 16, 'distribution': 'two-point'})
    (target / 'inputs.json').write_text(json.dumps(inputs, ensure_ascii=False, indent=2), encoding='utf-8')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode', choices=('prepare', 'digital', 'adaptive'))
    p.add_argument('work', type=Path)
    p.add_argument('output', type=Path)
    args = p.parse_args()
    if args.mode == 'prepare':
        prepare(args.work, args.output)
        return
    import qa_asr_physical as qa
    if args.mode == 'adaptive':
        qa.partition = partition
    args.output.mkdir(parents=True, exist_ok=False)
    qa.run(args.work, args.output, 'physical', 'large-v3')
    report = json.loads((args.output / 'physical.json').read_text(encoding='utf-8'))
    # The older diagnostic exited zero even if a nonspeech control was accepted.
    assert all('error' in report['controls'][name] for name in ('silence', 'noise'))


if __name__ == '__main__':
    main()
