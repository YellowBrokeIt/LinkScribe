"""Bound word expansion without dropping original text or acoustic evidence."""
from copy import deepcopy

import pytest
import enhancements


def _source(counts):
    segments = []
    position = 0
    for count in counts:
        start = position / 10
        words = [{"start": i / 10, "end": (i + 1) / 10, "word": " α"}
                 for i in range(position, position + count)]
        position += count
        segments.append({"start": start, "end": position / 10,
                         "text": "".join(w["word"] for w in words).strip(),
                         "_words": words})
    return segments


@pytest.mark.parametrize("counts,expected_timed,expected_fallback", [
    ([10000, 10000, 10000], 3, 0),
    ([10000, 10000, 10000, 1], 3, 1),
    ([8000, 8000, 8000, 8000], 3, 1),
    ([10000, 10000, 9999, 2, 1], 4, 1),
    ([100] * 320, 299, 21),
])
def test_word_budget_preserves_source_and_later_evidence(counts, expected_timed, expected_fallback):
    source = _source(counts)
    before = deepcopy(source)
    turns = [{"start": s["start"], "end": s["end"], "speaker": str(i % 2)}
             for i, s in enumerate(source)]
    result, warnings, timed = enhancements._word_speaker_alignment(source, turns)
    assert source == before
    assert len(result) == len(source)
    assert [s["text"] for s in result] == [s["text"] for s in source]
    assert [s["speaker"] for s in result] == [f"Speaker {i % 2 + 1}" for i in range(len(source))]
    assert all("_words" not in s for s in result)
    assert timed == expected_timed
    capacity = [w for w in warnings if "30,000-unit limit" in w]
    assert bool(capacity) == bool(expected_fallback)
    if capacity:
        assert f"in {expected_fallback} segment(s)" in capacity[0]
    assert not any("incomplete or inconsistent" in w for w in warnings)


def test_malformed_word_evidence_has_separate_warning():
    source = _source([10000, 10000, 10000, 2])
    source[-1]["_words"][0]["word"] = " wrong"
    result, warnings, timed = enhancements._word_speaker_alignment(source, [])
    assert [s["text"] for s in result] == [s["text"] for s in source]
    assert timed == 2
    assert any("30,000-unit limit in 1 segment(s)" in w for w in warnings)
    assert any("incomplete or inconsistent in 1 segment(s)" in w for w in warnings)
    assert all(s["speaker"] == "Unknown speaker" for s in result)


def test_source_segment_limit_remains_enforced():
    source = [{"start": 0, "end": 1, "text": "word"}] * 30001
    with pytest.raises(enhancements.EnhancementError, match="Too many segments"):
        enhancements._word_speaker_alignment(source, [])
