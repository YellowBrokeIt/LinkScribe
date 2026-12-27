"""Optional speaker timing must not sanitize damaged native evidence."""
from copy import deepcopy
import math
from numbers import Real

import pytest

from asr_timing import project_segments


def bound(start, end, duration):
    # Match the ordinary ASR interval policy: finite real inputs, positive
    # duration, and a final end clipped to the decoded recording.
    if (not isinstance(start, Real) or isinstance(start, bool) or
            not isinstance(end, Real) or isinstance(end, bool)):
        raise ValueError("Invalid timestamp")
    start, end = float(start), float(end)
    if (not math.isfinite(start) or not math.isfinite(end) or
            start < 0 or end <= start or start >= duration):
        raise ValueError("Invalid interval")
    return start, min(end, duration)


def example(text):
    baseline = [{"start": 0.1, "end": 1., "text": "First"},
                {"start": 2., "end": 3., "text": text}]
    raw = [{**item, "tokens": [i + 1]} for i, item in enumerate(baseline)]
    adjusted = [{**raw[0], "start": 0.2, "end": 0.9, "words": [
                    {"word": "First", "start": 0.2, "end": 0.9}]},
                {**raw[1], "start": 1.8, "end": 4., "words": [
                    {"word": text, "start": 1.8, "end": 4.}]}]
    return baseline, raw, adjusted


@pytest.mark.parametrize("text", ["Last words", "Τελευταίες λέξεις"])
@pytest.mark.parametrize("damaged", ["segment", "word", "both"])
def test_clamped_optional_end_is_not_timing_evidence(text, damaged):
    baseline, raw, adjusted = example(text)
    if damaged in ("segment", "both"):
        adjusted[1]["end"] = 400.
    if damaged in ("word", "both"):
        adjusted[1]["words"][0]["end"] = 400.
    before = deepcopy((baseline, raw, adjusted))
    result = project_segments(baseline, raw, adjusted, [True, True], [(0., 4.)] * 2, 4., bound)
    assert result.segments == [
        {"start": 0.2, "end": 0.9, "text": "First", "_words": adjusted[0]["words"]},
        {**baseline[1], "_words": []},
    ]
    assert result.provenance["status"] == "partial"
    assert result.provenance["original_timing_segments"] == 1
    assert result.provenance["word_timed_segments"] == 1
    assert len(result.warnings) == 2
    assert (baseline, raw, adjusted) == before


@pytest.mark.parametrize("text", ["Last words", "Τελευταίες λέξεις"])
def test_repeatable_valid_words_and_exact_recording_end(text):
    baseline, raw, adjusted = example(text)
    before = deepcopy((baseline, raw, adjusted))
    result = project_segments(baseline, raw, adjusted, [True, True], [(0., 4.)] * 2, 4., bound)
    assert result.segments[1] == {"start": 1.8, "end": 4., "text": text, "_words": adjusted[1]["words"]}
    assert result.provenance["status"] == "complete"
    assert result.warnings == []
    assert (baseline, raw, adjusted) == before


def test_iterator_cannot_certify_changed_interval_without_retained_words():
    baseline, raw, adjusted = example("Last words")
    adjusted[1]["words"] = iter(adjusted[1]["words"])
    result = project_segments(baseline, raw, adjusted, [True, True], [(0., 4.)] * 2, 4., bound)
    assert result.segments[1] == {**baseline[1], "_words": []}
    assert result.provenance["original_timing_segments"] == 1
    assert result.provenance["word_timed_segments"] == 1


def test_baseline_clipping_policy_not_changed():
    assert bound(2., 400., 4.) == (2., 4.)
    baseline, raw, adjusted = example("Last words")
    adjusted[1]["words"][0]["end"] = 4.
    baseline[1]["end"] = 4.
    raw[1]["end"] = 400.
    result = project_segments(baseline, raw, adjusted, [True, True], [(0., 4.)] * 2, 4., bound)
    assert result.provenance["status"] == "complete"
    assert result.segments[1]["end"] == 4.
