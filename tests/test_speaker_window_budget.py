"""Reject oversized acoustic window plans before materializing their entries."""
from dataclasses import replace
import random

import pytest

import diarization as speaker


@pytest.mark.parametrize("regions", [[{"start": False, "end": 40000}],
                                     [{"start": 0, "end": True}]])
def test_boolean_sample_coordinates_are_not_vad_evidence(regions):
    with pytest.raises(speaker.DiarizationError, match="invalid or overlapping"):
        speaker.make_windows(regions, speaker.DiarizationConfig())


@pytest.mark.parametrize("regions", [
    [{"start": 0, "end": 7200 * 16000}],
    [{"start": 0, "end": 40000}, {"start": 50000, "end": 110000}],
    [{"start": 0, "end": 70000}],  # two regular windows plus one tail
])
def test_rejected_region_is_not_enumerated(monkeypatch, regions):
    cfg = replace(speaker.DiarizationConfig(), max_windows=2)
    real_range = range
    observed = []

    def tracked_range(*args):
        observed.append(args[0])
        return real_range(*args)

    monkeypatch.setattr(speaker, "range", tracked_range, raising=False)
    with pytest.raises(speaker.DiarizationError, match="Too many speaker windows"):
        speaker.make_windows(regions, cfg)
    assert observed == ([0] if len(regions) == 2 else [])


def reference(regions, config):
    """Independent enumeration of the previous admitted geometry."""
    size = round(config.window_seconds * speaker.SAMPLE_RATE)
    hop = round(config.hop_seconds * speaker.SAMPLE_RATE)
    minimum = round(config.minimum_window_seconds * speaker.SAMPLE_RATE)
    windows, short = [], []
    for i, region in enumerate(regions):
        start, end = region["start"], region["end"]
        if end - start < minimum:
            short.append(i)
            continue
        starts = list(range(start, max(start + 1, end - size + 1), hop))
        last = max(start, end - size)
        if last - starts[-1] >= hop / 2:
            starts.append(last)
        windows.extend({"start": x, "end": min(x + size, end), "region": i} for x in starts)
    return windows, short


def test_randomized_geometry_and_exact_budget():
    rng = random.Random(20261202)
    for _ in range(1000):
        size = rng.uniform(.5, 5)
        cfg = replace(speaker.DiarizationConfig(), window_seconds=size,
                      hop_seconds=rng.uniform(.25, size), minimum_window_seconds=.5)
        regions = []
        end = 0
        for _ in range(rng.randint(1, 5)):
            start = end + rng.randint(0, 1000)
            end = start + rng.randint(1, 150000)
            regions.append({"start": start, "end": end})
        expected = reference(regions, cfg)
        count = len(expected[0])
        exact = replace(cfg, max_windows=max(2, count))
        assert speaker.make_windows(regions, exact) == expected
        if count > 2:
            with pytest.raises(speaker.DiarizationError, match="Too many speaker windows"):
                speaker.make_windows(regions, replace(cfg, max_windows=count - 1))
