"""Acoustic labels cannot extend outside the windows that support them."""
from dataclasses import replace
import random

import pytest

import diarization as speaker


def decision(label):
    return {"speaker": label, "similarity": 0.8, "margin": 0.2, "reason": None}


def window(start, end):
    return {"start": start, "end": end, "region": 0}


@pytest.mark.parametrize("end", [41600, 69999, 89999])
def test_omitted_near_duplicate_tail_is_explicitly_unassigned(end):
    regions = [{"start": 0, "end": end}]
    windows, short = speaker.make_windows(regions, speaker.DiarizationConfig())
    assert not short and windows[-1]["end"] < end
    turns = speaker.make_turns(regions, windows, [decision("Speaker 1")] * len(windows))
    assert turns[0]["end"] == round(windows[-1]["end"] / speaker.SAMPLE_RATE, 4)
    assert turns[1] == {"start": turns[0]["end"], "end": round(end / speaker.SAMPLE_RATE, 4),
                        "speaker": None, "similarity": None, "margin": None,
                        "reason": "uncovered_acoustic_tail"}


@pytest.mark.parametrize("windows", [
    [window(1000, 40000)],  # missing leading evidence
    [window(0, 30000), window(31000, 80000)],  # gap
    [window(0, 40000), window(0, 40000)],  # duplicate
    [window(0, 40000), window(10000, 30000)],  # reversed end
    [window(0, 90000)],  # outside region
    [window(False, 40000)],  # not a sample coordinate
    [window(0, 0)],  # empty
])
def test_invalid_window_geometry_is_rejected(windows):
    with pytest.raises(speaker.DiarizationError, match="ordered, contiguous"):
        speaker.make_turns([{"start": 0, "end": 80000}], windows,
                           [decision("Speaker 1")] * len(windows))


def test_unequal_windows_transition_stays_inside_both():
    regions = [{"start": 0, "end": 100000}]
    windows = [window(0, 20000), window(18000, 100000)]
    turns = speaker.make_turns(regions, windows, [decision("Speaker 1"), decision("Speaker 2")])
    assert turns[0]["end"] == turns[1]["start"] == 1.25
    assert turns[-1]["end"] == 6.25


@pytest.mark.parametrize("end", [20000, 40000, 50000, 60000, 70000, 100000])
def test_fully_covered_region_does_not_gain_unknown_tail(end):
    regions = [{"start": 0, "end": end}]
    windows, short = speaker.make_windows(regions, speaker.DiarizationConfig())
    assert not short and windows[-1]["end"] == end
    turns = speaker.make_turns(regions, windows, [decision("Speaker 1")] * len(windows))
    assert turns == [{"start": 0, "end": end / speaker.SAMPLE_RATE, **decision("Speaker 1")}]


def test_randomized_window_support_and_coverage():
    rng = random.Random(20261202)
    for _ in range(500):
        size = rng.randint(8, 40) / 8
        hop = rng.randint(2, int(size * 8)) / 8
        config = replace(speaker.DiarizationConfig(), window_seconds=size,
                         hop_seconds=hop, minimum_window_seconds=.5)
        start = rng.randint(0, 100000)
        end = start + rng.randint(8000, 500000)
        regions = [{"start": start, "end": end}]
        windows, short = speaker.make_windows(regions, config)
        assert not short
        decisions = [decision(f"Speaker {i+1}") for i in range(len(windows))]
        turns = speaker.make_turns(regions, windows, decisions)
        assert turns[0]["start"] == round(start / speaker.SAMPLE_RATE, 4)
        assert turns[-1]["end"] == round(end / speaker.SAMPLE_RATE, 4)
        assert all(t["start"] < t["end"] for t in turns)
        assert all(a["end"] == b["start"] for a, b in zip(turns, turns[1:]))
        for turn, w in zip(turns, windows):
            assert turn["speaker"] is not None
            assert turn["start"] >= round(w["start"] / speaker.SAMPLE_RATE, 4)
            assert turn["end"] <= round(w["end"] / speaker.SAMPLE_RATE, 4)
        if round(windows[-1]["end"] / speaker.SAMPLE_RATE, 4) < round(end / speaker.SAMPLE_RATE, 4):
            assert len(turns) == len(windows) + 1 and turns[-1]["speaker"] is None
        else:
            assert len(turns) == len(windows)
