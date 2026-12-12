"""Closing decisions retain mandatory context when optional neighbors are too large."""
import copy
import math

import pytest

import source_highlights as highlights


EN = "The final decision was that 18 items may be published only with permission, not 30."
EL = "Η τελική απόφαση ήταν ότι δεν επιτρέπεται η δημοσίευση χωρίς γραπτή άδεια."


def source(neighbor, closing):
    texts = [f"Inventory record {i}." for i in range(12)] + [neighbor] + closing
    return [{"start": i * 3.25, "end": i * 3.25 + 3, "text": text,
             "speaker": f"Speaker {i % 2 + 1}"} for i, text in enumerate(texts)]


def verify(segments):
    original = copy.deepcopy(segments)
    result = highlights.select_highlights(segments)
    highlights.validate_highlights(result, segments)
    assert result == highlights.select_highlights(segments)
    assert original == segments
    budget = min(highlights.MAX_EXCERPT_BYTES,
                 max(3000, math.ceil(sum(len(s["text"].encode("utf-8")) for s in segments) * .4)))
    assert sum(len(e["text"].encode("utf-8")) for e in result["excerpts"]) <= budget
    assert highlights.WHOLE_NOTICE not in result["warnings"]
    return {i for e in result["excerpts"] for i in e["segment_indices"]}


@pytest.mark.parametrize("decision,continuation", [
    (EN, "This permission applies only after Maria gives written consent."),
    (EL, "Μόνο αν δοθεί γραπτή άδεια μπορεί να δημοσιευτεί το υλικό."),
])
@pytest.mark.parametrize("repeats", [100, 150, 300])
def test_closing_decision_survives_large_optional_neighbor(decision, continuation, repeats):
    segments = source("Routine warehouse inventory details. " * repeats, [decision, continuation])
    selected = verify(segments)
    assert {13, 14} <= selected
    # The complete decision group fits; the long unrelated neighbor does not
    # have to accompany it merely to satisfy optional context selection.
    assert 12 not in selected


@pytest.mark.parametrize("decision", [EN, EL])
def test_closing_decision_without_optional_context_conflict(decision):
    segments = source("Routine warehouse inventory details. " * 20, [decision])
    assert 13 in verify(segments)


@pytest.mark.parametrize("closing", [
    ["Thanks for attending."],
    ["The final decision must not be published without permission. " * 600],
    ["Correction: the final decision is not to publish without permission."],
])
def test_does_not_force_filler_oversized_or_dependent_group(closing):
    segments = source("Routine warehouse inventory details. " * 300, closing)
    assert 13 not in verify(segments)
