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


def test_spooled_pcm_is_bit_exact_and_closed(monkeypatch, tmp_path):
    # Exercise every possible PCM sample value, repeated across multiple read
    # blocks and past the real spool's in-memory threshold, plus a partial tail.
    import tempfile

    captured = []
    make_spool = tempfile.SpooledTemporaryFile

    def tracked_spool(**kwargs):
        spool = make_spool(**kwargs)
        captured.append(spool)
        return spool

    monkeypatch.setattr(app.tempfile, "SpooledTemporaryFile", tracked_spool)
    monkeypatch.setattr(app, "DATA_DIR", tmp_path)
    values = np.arange(-32768, 32768, dtype=np.int16)
    full = Frame(np.tile(values, 65))
    tail = Frame([-32768, -1, 0, 1, 32767])
    fake_av(monkeypatch, [Frame([1])], [full], [tail])
    monkeypatch.setattr(app, "MAX_SECONDS", full.samples + tail.samples)
    actual = app._decode_bounded_audio("owned", sampling_rate=4)
    expected = np.concatenate((full.values, tail.values)).astype(np.float32) / 32768.0
    np.testing.assert_array_equal(actual, expected)
    assert actual.dtype == np.float32 and actual.flags.c_contiguous
    assert len(captured) == 1 and captured[0]._rolled and captured[0].closed
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("failure", ["create", "write", "short_write", "seek", "read", "short_read"])
def test_pcm_spool_failure_does_not_publish_audio(monkeypatch, failure):
    import io

    captured = []

    class BrokenSpool(io.BytesIO):
        def write(self, data):
            if failure == "write":
                raise OSError("disk full")
            if failure == "short_write":
                return 0
            return super().write(data)

        def seek(self, offset, *args):
            if failure == "seek":
                raise OSError("seek failed")
            return super().seek(offset, *args)

        def read(self, size):
            if failure == "read":
                raise OSError("read failed")
            if failure == "short_read":
                return b""
            return super().read(size)

    def make_spool(**kwargs):
        if failure == "create":
            raise OSError("disk full")
        spool = BrokenSpool()
        captured.append(spool)
        return spool

    monkeypatch.setattr(app.tempfile, "SpooledTemporaryFile", make_spool)
    events = fake_av(monkeypatch, [Frame([1])], [Frame([1, 2])])
    with pytest.raises(app.ReadableError, match="temporary audio storage"):
        app._decode_bounded_audio("owned", sampling_rate=4)
    if captured:
        assert captured[0].closed and events[-1] == "closed"


def test_small_pcm_does_not_spill(monkeypatch, tmp_path):
    captured = []
    make_spool = app.tempfile.SpooledTemporaryFile

    def tracked_spool(**kwargs):
        spool = make_spool(**kwargs)
        captured.append(spool)
        return spool

    monkeypatch.setattr(app.tempfile, "SpooledTemporaryFile", tracked_spool)
    monkeypatch.setattr(app, "DATA_DIR", tmp_path)
    fake_av(monkeypatch, [Frame([1])], [Frame([1, 2])])
    np.testing.assert_array_equal(app._decode_bounded_audio("owned", sampling_rate=4),
                                  np.array([1, 2], dtype=np.float32) / 32768.0)
    assert len(captured) == 1 and not captured[0]._rolled and captured[0].closed
    assert not list(tmp_path.iterdir())


def test_real_pyav_spilled_pcm_matches_existing_frontend(monkeypatch, tmp_path):
    pytest.importorskip("av")
    pytest.importorskip("faster_whisper")
    from faster_whisper.audio import decode_audio

    captured = []
    make_spool = app.tempfile.SpooledTemporaryFile

    def tracked_spool(**kwargs):
        spool = make_spool(**kwargs)
        captured.append(spool)
        return spool

    path = tmp_path / "owned-long.wav"
    with wave.open(str(path), "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(16000)
        block = np.arange(-32768, 32768, dtype="<i2").tobytes()
        for _ in range(65):
            writer.writeframesraw(block)
        writer.writeframes(np.array([1, -2, 32767], dtype="<i2").tobytes())
    expected = decode_audio(str(path), sampling_rate=16000)
    monkeypatch.setattr(app.tempfile, "SpooledTemporaryFile", tracked_spool)
    monkeypatch.setattr(app, "DATA_DIR", tmp_path)
    actual = app._decode_bounded_audio(str(path), sampling_rate=16000)
    np.testing.assert_array_equal(actual, expected)
    assert len(captured) == 1 and captured[0]._rolled and captured[0].closed
    assert list(tmp_path.iterdir()) == [path]


def test_large_frame_rolls_before_write_and_closes_on_failure(monkeypatch, tmp_path):
    captured = []
    make_spool = app.tempfile.SpooledTemporaryFile

    def tracked_spool(**kwargs):
        spool = make_spool(**kwargs)
        captured.append(spool)

        def fail_write(values):
            assert spool._rolled  # the frame must not first enter BytesIO
            raise OSError("disk full")

        spool.write = fail_write
        return spool

    monkeypatch.setattr(app.tempfile, "SpooledTemporaryFile", tracked_spool)
    monkeypatch.setattr(app, "DATA_DIR", tmp_path)
    full = Frame(np.ones(4 * 1024 * 1024 + 1, dtype=np.int16))
    fake_av(monkeypatch, [Frame([1])], [full])
    monkeypatch.setattr(app, "MAX_SECONDS", full.samples)
    with pytest.raises(app.ReadableError, match="temporary audio storage"):
        app._decode_bounded_audio("owned", sampling_rate=4)
    assert len(captured) == 1 and captured[0].closed
    assert not list(tmp_path.iterdir())
