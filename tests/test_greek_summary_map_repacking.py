"""Exercise the Greek map workload change without claiming model quality."""
from copy import deepcopy
import json
from pathlib import Path

import enhancements as e
import pytest


CASES = json.loads((Path(__file__).parent / "fixtures/summary_quality_cases.json").read_text(encoding="utf-8"))["cases"]


def test_retained_long_greek_source_repacked_without_loss():
    case = next(c for c in CASES if c["id"] == "summary-long-el-photo-archive")
    source = deepcopy(case["segments"])
    original = deepcopy(source)
    baseline = e._summary_source_chunks(source)
    candidate = e._summary_source_chunks(source, source_language="el")
    assert len(baseline) == 7 and len(candidate) == 11
    assert len(e._summary_excerpt(baseline[0]).encode("utf-8")) == 2412
    assert len(e._summary_excerpt(candidate[0]).encode("utf-8")) == 1597
    assert max(len(e._summary_excerpt(g).encode("utf-8")) for g in candidate) <= 2200
    assert [part for g in candidate for part in g] == [part for g in baseline for part in g]
    assert source == original


@pytest.mark.parametrize("case", [c for c in CASES if c["id"] != "summary-long-el-photo-archive"], ids=lambda c: c["id"])
def test_other_retained_cases_keep_exact_original_grouping(case):
    source = case["segments"]
    assert e._summary_source_chunks(source, source_language=case["source_language"]) == e._summary_source_chunks(source)


def test_long_single_part_above_target_is_not_split_again():
    source = [{"start": 0, "text": "α" * 1400}, {"start": 10, "text": "β" * 1400}]
    chunks = e._summary_source_chunks(source, source_language="el")
    assert len(chunks) == 2
    assert [p["text"] for g in chunks for p in g] == [s["text"] for s in source]
    assert all(2200 < len(e._summary_excerpt(g).encode("utf-8")) <= 3200 for g in chunks)
