"""One frontend per process, with deterministic input and optional result file."""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import time

import numpy as np
from bounded_mel import bounded_mel


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('baseline', 'bounded'))
    parser.add_argument('seconds', type=int, choices=(600, 7200))
    parser.add_argument('--reference', action='store_true')
    parser.add_argument('--save', type=Path)
    args = parser.parse_args()
    if args.mode == 'baseline' and args.seconds > 600:
        parser.error('Unbounded two-hour baseline is deliberately not run')
    if args.reference:
        from test_bounded_mel import Reference
        model = Reference()
    else:
        from faster_whisper.feature_extractor import FeatureExtractor
        model = FeatureExtractor()
    audio = np.empty(args.seconds * 16000, dtype=np.float32)
    rng = np.random.default_rng(42)
    for i in range(0, audio.size, 16000):
        audio[i:i+16000] = rng.standard_normal(min(16000, audio.size-i), dtype=np.float32) * (.05 if i % 48000 else .00001)
    start = time.monotonic()
    result = (model(audio, padding=480000) if args.mode == 'baseline' else
              bounded_mel(model, audio, 480000))
    elapsed = time.monotonic() - start
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    assert result.shape == (80, args.seconds * 100 + 3000) and result.dtype == np.float32
    digest = hashlib.sha256()
    for row in result:
        assert np.isfinite(row).all()
        digest.update(row.tobytes())
    if args.save:
        np.save(args.save, result, allow_pickle=False)
    print(json.dumps(dict(mode=args.mode, reference=args.reference, seconds=args.seconds,
                          shape=result.shape, elapsed_seconds=elapsed, extraction_peak_rss_bytes=peak,
                          sha256=digest.hexdigest(), min=float(result.min()), max=float(result.max()))))


if __name__ == '__main__':
    main()
