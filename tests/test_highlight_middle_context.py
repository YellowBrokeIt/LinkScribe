"""Bounded non-closing decisions must not disappear behind optional neighbors."""
import copy
import math

import pytest

import source_highlights as highlights


@pytest.mark.parametrize("decision,qualification", [
    ("The committee approved 18 items, not 30, only with written permission.",
     "This permission applies only after Maria gives written consent."),
    ("Η επιτροπή αποφάσισε να μην δημοσιεύσει 30 έγγραφα χωρίς γραπτή άδεια.",
     "Μόνο αν δοθεί γραπτή άδεια μπορούν να δημοσιευτούν 18 έγγραφα."),
])
@pytest.mark.parametrize("repeats", [120, 180, 300])
def test_middle_decision_with_large_optional_neighbors(decision, qualification, repeats):
    texts = ([f"Inventory record {i}." for i in range(12)]
             + ["Routine warehouse inventory details. " * repeats, decision, qualification,
                "Routine warehouse inventory details. " * repeats]
             + [f"Archive record {i}." for i in range(12)])
    source = [{"start": i * 3.25, "end": i * 3.25 + 3, "text": text,
               "speaker": f"Speaker {i % 2 + 1}"} for i, text in enumerate(texts)]
    original = copy.deepcopy(source)
    result = highlights.select_highlights(source)
    highlights.validate_highlights(result, source)
    assert result == highlights.select_highlights(source)
    assert source == original
    budget = min(highlights.MAX_EXCERPT_BYTES,
                 max(3000, math.ceil(sum(len(s["text"].encode("utf-8")) for s in source) * .4)))
    assert sum(len(e["text"].encode("utf-8")) for e in result["excerpts"]) <= budget
    assert highlights.WHOLE_NOTICE not in result["warnings"]
    selected = {i for e in result["excerpts"] for i in e["segment_indices"]}
    assert {13, 14} <= selected
    assert not {12, 15} & selected


@pytest.mark.parametrize("middle", [
    "Thanks for attending.",
    "Correction: the committee approved 18 items, not 30, only with written permission.",
    "The committee approved 18 items, not 30, only with written permission. " * 500,
])
def test_middle_filler_or_ineligible_group_is_not_forced(middle):
    texts = ([f"Inventory record {i}." for i in range(12)]
             + ["Routine warehouse inventory details. " * 180, middle,
                "Routine warehouse inventory details. " * 180]
             + [f"Archive record {i}." for i in range(12)])
    source = [{"start": i * 3.25, "end": i * 3.25 + 3, "text": text}
              for i, text in enumerate(texts)]
    result = highlights.select_highlights(source)
    highlights.validate_highlights(result, source)
    assert 13 not in {i for e in result["excerpts"] for i in e["segment_indices"]}
    assert highlights.WHOLE_NOTICE not in result["warnings"]
