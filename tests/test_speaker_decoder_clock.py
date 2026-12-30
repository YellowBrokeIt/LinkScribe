"""Speaker audio uses the recognition sample clock and honest setup errors."""
import sys
from types import SimpleNamespace

import numpy as np
import pytest

from diarization import DiarizationError, decode_mono


class Frame:
    def __init__(self, values, pts):
        self.values = np.array(values, dtype=np.float32)
        self.pts = pts

    def to_ndarray(self):
        return self.values.reshape(1, -1)


class Media:
    def __init__(self, frames, duration=None, audio=True):
        self.frames = frames
        self.duration = duration
        self.streams = SimpleNamespace(audio=[object()] if audio else [])

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        pass

    def decode(self, *, audio):
        assert audio == 0
        yield from self.frames


def install_av(monkeypatch, frames, *, duration=None, audio=True, flush=(), strict=True):
    class Resampler:
        def __init__(self, *, format, layout, rate):
            assert (format, layout, rate) == ("flt", "mono", 16000)

        def resample(self, frame):
            if frame is None:
                return [Frame(flush, None)] if len(flush) else []
            if strict and frame.pts is not None:
                raise ValueError("controlled resampler rejects demuxer timestamps")
            return [frame]

    module = SimpleNamespace(open=lambda _path: Media(frames, duration, audio),
                             AudioResampler=Resampler, time_base=1_000_000)
    monkeypatch.setitem(sys.modules, "av", module)
    return module


@pytest.mark.parametrize("timestamps", [(0, 100000), (500, 10), (None, 42), (None, None)])
def test_sample_clock_keeps_samples_and_flush(monkeypatch, tmp_path, timestamps):
    frames = [Frame([0.25, -0.5], timestamps[0]), Frame([0.75], timestamps[1])]
    install_av(monkeypatch, frames, flush=[-0.125])
    output = decode_mono(tmp_path / "sample.wav", 1)
    assert output.dtype == np.float32
    np.testing.assert_array_equal(output, [0.25, -0.5, 0.75, -0.125])


@pytest.mark.parametrize("missing", ["open", "AudioResampler", "time_base"])
def test_missing_decoder_api_is_not_corrupt_media(monkeypatch, tmp_path, missing):
    module = install_av(monkeypatch, [Frame([0.5], None)], duration=100000)
    delattr(module, missing)
    with pytest.raises(DiarizationError, match="working PyAV audio decoder"):
        decode_mono(tmp_path / "sample.wav", 1)


def test_missing_package_is_a_setup_error(monkeypatch, tmp_path):
    monkeypatch.setitem(sys.modules, "av", None)
    with pytest.raises(DiarizationError, match="working PyAV audio decoder"):
        decode_mono(tmp_path / "sample.wav", 1)


@pytest.mark.parametrize("time_base", [0, -1, True, None, "1000000"])
def test_invalid_time_base_is_a_setup_error(monkeypatch, tmp_path, time_base):
    module = install_av(monkeypatch, [Frame([0.5], None)], duration=100000)
    module.time_base = time_base
    with pytest.raises(DiarizationError, match="working PyAV audio decoder"):
        decode_mono(tmp_path / "sample.wav", 1)


@pytest.mark.parametrize("mode,match", [("duration", "duration limit"), ("samples", "duration limit"),
                                       ("nan", "invalid audio samples"), ("no_audio", "no audio stream"),
                                       ("empty", "no decoded audio")])
def test_existing_media_guards_are_retained(monkeypatch, tmp_path, mode, match):
    frames = [Frame([0.5], None)]
    kwargs = {}
    limit = 1
    if mode == "duration":
        kwargs["duration"] = 2_000_000
    elif mode == "samples":
        limit = 1 / 16000
        kwargs["flush"] = [0.25]
    elif mode == "nan":
        frames = [Frame([float("nan")], None)]
    elif mode == "no_audio":
        kwargs["audio"] = False
    elif mode == "empty":
        frames = []
    install_av(monkeypatch, frames, **kwargs)
    with pytest.raises(DiarizationError, match=match):
        decode_mono(tmp_path / "sample.wav", limit)
