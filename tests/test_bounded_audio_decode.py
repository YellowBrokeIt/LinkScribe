"""Bound the decoded PCM before allocating/copying overflow; preserve real frontend parity."""
import sys
import wave
from types import SimpleNamespace

import numpy as np
import pytest

import app


class Frame:
    def __init__(self, values):
        self.values = np.array(values, dtype=np.int16)
        self.samples = len(values)
        self.pts = 5
        self.copies = 0

    def to_ndarray(self):
        self.copies += 1
        return self.values.reshape(1, -1)


class InvalidDataError(Exception):
    pass


def fake_av(monkeypatch, frames, outputs, flushed=()):
    events = []

    class Container:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            events.append("closed")

        def decode(self, *, audio):
            assert audio == 0
            # Explicit iterator allows the caller to recover from one invalid frame.
            class Iterator:
                def __iter__(self):
                    return self

                def __next__(self):
                    item = next(source)
                    events.append("read")
                    if isinstance(item, Exception):
                        raise item
                    return item
            source = iter(frames)
            return Iterator()

    class Fifo:
        samples = 0

        def write(self, frame):
            assert frame.pts is None
            self.samples += frame.samples

        def read(self):
            self.samples = 0
            return object()

    class Resampler:
        def __init__(self, **options):
            assert options == dict(format="s16", layout="mono", rate=4)

        def resample(self, frame):
            events.append("flush" if frame is None else "resample")
            return flushed if frame is None else outputs

    monkeypatch.setitem(sys.modules, "av", SimpleNamespace(
        open=lambda *a, **k: Container(), error=SimpleNamespace(InvalidDataError=InvalidDataError),
        audio=SimpleNamespace(fifo=SimpleNamespace(AudioFifo=Fifo),
                              resampler=SimpleNamespace(AudioResampler=Resampler))))
    monkeypatch.setattr(app, "MAX_SECONDS", 2)
    return events


def test_exact_limit_and_flush_preserve_samples(monkeypatch):
    first = Frame([-32768, 0, 32767, 1, -1, 200])
    last = Frame([10, -10])
    events = fake_av(monkeypatch, [InvalidDataError(), Frame([1])], [first], [last])
    actual = app._decode_bounded_audio("owned", sampling_rate=4)
    expected = np.array([-32768, 0, 32767, 1, -1, 200, 10, -10], dtype=np.float32) / 32768
    np.testing.assert_array_equal(actual, expected)
    assert actual.dtype == np.float32
    assert events == ["read", "read", "resample", "flush", "closed"]


@pytest.mark.parametrize("during_flush", [False, True])
def test_over_limit_never_copies_overflow_frame(monkeypatch, during_flush):
    first = Frame([1] * 8)
    overflow = Frame([2])
    events = fake_av(monkeypatch, [Frame([1])], [first] if during_flush else [first, overflow],
                     [overflow] if during_flush else [])
    with pytest.raises(app.ReadableError, match="2-hour limit"):
        app._decode_bounded_audio("owned", sampling_rate=4)
    assert first.copies == 1 and overflow.copies == 0
    assert events[-1] == "closed"
    if not during_flush:
        assert "flush" not in events


def test_empty_decode_is_not_published(monkeypatch):
    events = fake_av(monkeypatch, [], [])
    with pytest.raises(ValueError, match="No decodable"):
        app._decode_bounded_audio("owned", sampling_rate=4)
    assert events == ["flush", "closed"]


@pytest.mark.parametrize("rate,channels", [(8000, 2), (16000, 1), (44100, 2), (48000, 1)])
def test_real_pyav_matches_existing_frontend(tmp_path, rate, channels):
    pytest.importorskip("av")
    pytest.importorskip("faster_whisper")
    from faster_whisper.audio import decode_audio

    path = tmp_path / "owned.wav"
    # Include partial final frames, quiet signals and both positive/negative PCM.
    source = (np.arange((rate + 37) * channels, dtype=np.int64) % 65536 - 32768).astype("<i2")
    with wave.open(str(path), "wb") as writer:
        writer.setnchannels(channels)
        writer.setsampwidth(2)
        writer.setframerate(rate)
        writer.writeframes(source.tobytes())
    expected = decode_audio(str(path), sampling_rate=16000)
    actual = app._decode_bounded_audio(str(path), sampling_rate=16000)
    np.testing.assert_array_equal(actual, expected)


def test_oversized_stream_stops_before_reading_remaining_frames(monkeypatch):
    first = Frame([1])
    first.samples = 500000
    overflow = Frame([1] * 9)
    events = fake_av(monkeypatch, [first, Frame([2]), Frame([3])], [overflow])
    with pytest.raises(app.ReadableError, match="2-hour limit"):
        app._decode_bounded_audio("owned", sampling_rate=4)
    assert overflow.copies == 0
    assert events == ["read", "resample", "closed"]
