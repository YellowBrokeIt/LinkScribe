"""Preserve timing rollback semantics while bounding cascading conflicts."""
from copy import deepcopy
import random

import pytest
import asr_timing


def _baseline(n):
    return [{"start": i * 0.2, "end": (i + 1) * 0.2, "text": f"λέξη {i}"}
            for i in range(n)]


def _cascade(n):
    baseline = _baseline(n)
    candidates = [{**s, "start": max(0, s["start"] - 0.12),
                   "end": s["end"] - 0.12, "_words": [{"word": s["text"]}]}
                  for s in baseline]
    candidates[0]["end"] = 0.16
    return candidates, baseline


def _reference(candidates, baseline):
    """Original synchronous full-scan rollback, independent of production helper."""
    output, reverted = deepcopy(candidates), set()
    for _ in range(len(output) + 1):
        incident = {index for i, (left, right) in enumerate(zip(output, output[1:]))
                    if right["start"] < left["end"] - 1e-9 for index in (i, i + 1)}
        if not incident:
            return output, reverted
        assert incident - reverted
        for index in incident:
            output[index].update(start=baseline[index]["start"], end=baseline[index]["end"], _words=[])
        reverted.update(incident)
    raise AssertionError("reference did not converge")


def test_cascade_linear_edge_work(monkeypatch):
    candidates, baseline = _cascade(500)
    before = deepcopy((candidates, baseline))
    original = asr_timing._conflicts
    examined = 0

    def counted(segments, edges=None):
        nonlocal examined
        examined += len(segments) - 1 if edges is None else len(edges)
        return original(segments) if edges is None else original(segments, edges)

    monkeypatch.setattr(asr_timing, "_conflicts", counted)
    result, reverted = asr_timing.resolve_interval_conflicts(candidates, baseline, 7200)
    assert (candidates, baseline) == before
    assert reverted == set(range(500))
    assert result == [{**s, "_words": []} for s in baseline]
    assert examined <= 4 * len(baseline)


def test_randomized_equivalence_and_no_source_mutation():
    rng = random.Random(25374)
    for _ in range(600):
        baseline = _baseline(rng.randint(1, 80))
        candidates = []
        for s in baseline:
            start = max(0, s["start"] + rng.uniform(-0.19, 0.19))
            end = max(start + 0.001, s["end"] + rng.uniform(-0.19, 0.19))
            candidates.append({**s, "start": start, "end": end, "_words": [{"word": s["text"]}]})
        before = deepcopy((candidates, baseline))
        assert asr_timing.resolve_interval_conflicts(candidates, baseline, 7200) == _reference(candidates, baseline)
        assert (candidates, baseline) == before


def test_no_conflict_preserves_all_word_evidence():
    candidates, baseline = _cascade(30)
    candidates[0]["end"] = candidates[1]["start"]
    result, reverted = asr_timing.resolve_interval_conflicts(candidates, baseline, 7200)
    assert result == candidates and not reverted
    assert result is not candidates


@pytest.mark.parametrize("kind", ["baseline_overlap", "changed_text", "invalid_time", "empty"])
def test_rejects_invalid_original_contract(kind):
    candidates, baseline = _cascade(3)
    if kind == "baseline_overlap":
        baseline[1]["start"] -= 0.01
    elif kind == "changed_text":
        candidates[1]["text"] = "different"
    elif kind == "invalid_time":
        candidates[1]["start"] = float("nan")
    else:
        candidates.clear()
    with pytest.raises(asr_timing.TimingUnavailable):
        asr_timing.resolve_interval_conflicts(candidates, baseline, 7200)
