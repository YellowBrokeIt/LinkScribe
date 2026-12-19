"""Measure exact bounded decoder at the two-hour cap with synthetic PCM frames.

Run in a fresh Linux process for each source version; not a native ASR benchmark.
Usage: python benchmark.py /path/to/LinkScribe
"""
import hashlib
import json
from pathlib import Path
import resource
import sys
import tempfile
import time
from types import SimpleNamespace

import numpy as np

root = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(root))
import app


class Frame:
    def __init__(self, values):
        self.values = values
        self.samples = len(values)
        self.pts = None

    def to_ndarray(self):
        return self.values.reshape(1, -1)


# Repeat a deterministic signed-int16 ramp; include a final partial FIFO.
values = np.arange(500000, dtype=np.int64).astype(np.int16)


class Container:
    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def decode(self, *, audio):
        assert audio == 0
        for _ in range(230):
            yield Frame(values)
        yield Frame(values[:200000])


class Fifo:
    samples = 0

    def write(self, frame):
        self.frame = frame
        self.samples = frame.samples

    def read(self):
        self.samples = 0
        return self.frame


class Resampler:
    def __init__(self, **options):
        assert options == dict(format="s16", layout="mono", rate=16000)

    def resample(self, frame):
        return [] if frame is None else [frame]


sys.modules["av"] = SimpleNamespace(
    open=lambda *a, **k: Container(), error=SimpleNamespace(InvalidDataError=ValueError),
    audio=SimpleNamespace(fifo=SimpleNamespace(AudioFifo=Fifo),
                          resampler=SimpleNamespace(AudioResampler=Resampler)))

with tempfile.TemporaryDirectory() as directory:
    app.DATA_DIR = Path(directory)
    started = time.monotonic()
    audio = app._decode_bounded_audio("synthetic", sampling_rate=16000)
    elapsed = time.monotonic() - started
    assert len(audio) == 115200000 and audio.dtype == np.float32
    assert audio.flags.c_contiguous and not list(app.DATA_DIR.iterdir())
    print(json.dumps({"samples": len(audio), "waveform_bytes": audio.nbytes,
                      "waveform_sha256": hashlib.sha256(memoryview(audio)).hexdigest(),
                      "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      "decode_seconds": round(elapsed, 6),
                      "app_sha256": hashlib.sha256((root / "app.py").read_bytes()).hexdigest()}))
