"""Keep optional speaker-word estimates inside their actual encoder window."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

import pytest

import app
import asr_timing


@pytest.mark.parametrize("start,end,accepted", [
    (30.0, 30.9, True),
    (30.02, 30.9, True),
    (29.99, 30.9, False),
    (30.0, 31.01, False),
    (30.0 - 5e-10, 30.9, True),
    (30.02, 31.0 + 5e-10, True),
])
def test_word_estimate_stays_inside_encoder_window(start, end, accepted):
    baseline = [{"start": 30.1, "end": 30.8, "text": "First"},
                {"start": 32, "end": 33, "text": "Next"}]
    raw = [{**s, "tokens": [i + 1]} for i, s in enumerate(baseline)]
    adjusted = [{**raw[0], "start": 30.0, "end": 31.0,
                 "words": [{"word": " First", "start": start, "end": end}]},
                {**raw[1], "words": [{"word": " Next", "start": 32, "end": 33}]}]
    before = deepcopy((baseline, raw, adjusted))
    result = asr_timing.project_segments(baseline, raw, adjusted, [True, True],
                                         [(30, 31), (32, 34)], 40, app._bounded_asr_interval)
    assert (baseline, raw, adjusted) == before
    assert result.segments[1] == {**baseline[1], "_words": adjusted[1]["words"]}
    if accepted:
        assert result.segments[0] == {**baseline[0], "start": 30.0, "end": 31.0,
                                       "_words": adjusted[0]["words"]}
        assert result.provenance["status"] == "complete" and not result.warnings
    else:
        assert result.segments[0] == {**baseline[0], "_words": []}
        assert result.provenance["status"] == "partial"
        assert result.provenance["original_timing_segments"] == 1
        assert result.provenance["word_timed_segments"] == 1 and len(result.warnings) == 2


def test_in_window_word_can_use_existing_segment_tolerance():
    baseline = [{"start": 30.1, "end": 30.9, "text": "Greek Ελληνικά"}]
    raw = [{**baseline[0], "tokens": [1, 2]}]
    words = [{"word": " Greek", "start": 30.07, "end": 30.5},
             {"word": " Ελληνικά", "start": 30.5, "end": 30.93}]
    result = asr_timing.project_segments(baseline, raw, [{**raw[0], "words": words}],
                                         [True], [(30, 31)], 40, app._bounded_asr_interval)
    assert result.segments == [{**baseline[0], "_words": words}]
    assert not result.warnings


def test_ordinary_end_clamp_does_not_certify_optional_timing():
    baseline = [{"start": 30, "end": 30.95, "text": "Tail"}]
    raw = [{**baseline[0], "tokens": [1]}]
    adjusted = [{**raw[0], "end": 31.02,
                 "words": [{"word": " Tail", "start": 30, "end": 31.02}]}]
    result = asr_timing.project_segments(baseline, raw, adjusted, [True], [(30, 31)], 31,
                                         app._bounded_asr_interval)
    # Ordinary recognition still clips at the recording boundary; optional
    # timing must not convert clipped estimates into speaker evidence.
    assert app._bounded_asr_interval(30, 31.02, 31) == (30, 31)
    assert result.segments == [{**baseline[0], "_words": []}]
    assert result.provenance["status"] == "partial"
    assert result.provenance["original_timing_segments"] == 1
    assert result.provenance["word_timed_segments"] == 0 and len(result.warnings) == 2


def test_retained_native_window_overrun_still_falls_back():
    path = (Path(__file__).resolve().parents[1] / "docs/asr-official-tail-2026-11-28/"
            "alignment-only-results/official_tears_of_steel-report.json")
    assert hashlib.sha256(path.read_bytes()).hexdigest() == \
        "abf6ad93ec75a2a3c95138e3e8c2d9181e2daf52b01edc7a9c8eb5b57a384f17"
    events = json.loads(path.read_text(encoding="utf-8"))["alignment_only_protocol"]["events"]
    native = next(e["segment"] for e in events if e.get("kind") == "asr_segment_created"
                  and e["segment"]["id"] == 21)
    start = native["seek"] / 100
    assert native["words"][0]["start"] < start
    baseline = [{"start": native["start"], "end": native["end"], "text": native["text"].strip()}]
    result = asr_timing.project_segments(baseline, [native], [deepcopy(native)], [True],
                                         [(start, start + 30)], start + 30, app._bounded_asr_interval)
    assert result.segments == [{**baseline[0], "_words": []}]
    assert result.provenance["word_timed_segments"] == 0 and result.warnings
