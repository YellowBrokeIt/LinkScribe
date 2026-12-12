"""Malformed optional word evidence must not abort or corrupt speaker labeling."""
from copy import deepcopy

import enhancements
import pytest


@pytest.mark.parametrize("start,end,word_start,word_end", [
    (0, 2, -0.02, 1),
    (7199, 7200.1, 7199, 7200.12),
    (0, 2, False, 1),
    (0, 2, 0, True),
    (0, 2, "0", 1),
    (0, 2, 0, "1"),
    (0, 2, 0, 10**400),
])
def test_invalid_optional_words_preserve_whole_segment(start, end, word_start, word_end):
    source = [{"start": start, "end": end, "text": "Ολόκληρο κείμενο",
               "metadata": {"original": True},
               "_words": [{"start": word_start, "end": word_end, "word": "Ολόκληρο κείμενο"}]}]
    before = deepcopy(source)
    turns = [{"start": start, "end": end, "speaker": "a"}]
    result, warnings, timed = enhancements._word_speaker_alignment(source, turns)
    assert source == before
    assert result == [{"start": start, "end": end, "text": "Ολόκληρο κείμενο",
                       "metadata": {"original": True}, "speaker": "Speaker 1"}]
    assert timed == 0
    assert any("incomplete or inconsistent in 1 segment(s)" in w for w in warnings)


def test_invalid_first_word_range_does_not_discard_later_valid_evidence():
    source = [{"start": 0, "end": 2, "text": "First", "_words": [
                   {"start": -0.01, "end": 1.5, "word": "First"}]},
              {"start": 2, "end": 4, "text": "Second third", "_words": [
                   {"start": 2.1, "end": 2.9, "word": "Second"},
                   {"start": 3.1, "end": 3.9, "word": " third"}]}]
    turns = [{"start": 0, "end": 2, "speaker": "a"},
             {"start": 2, "end": 3, "speaker": "b"},
             {"start": 3, "end": 4, "speaker": "a"}]
    before = deepcopy(source)
    result, warnings, timed = enhancements._word_speaker_alignment(source, turns)
    assert source == before
    assert [(s["start"], s["end"], s["text"], s["speaker"]) for s in result] == [
        (0, 2, "First", "Speaker 1"), (2.1, 2.9, "Second", "Speaker 2"),
        (3.1, 3.9, "third", "Speaker 1")]
    assert timed == 1
    assert any("incomplete or inconsistent in 1 segment(s)" in w for w in warnings)


@pytest.mark.parametrize("start,end", [(0, 1), (7199, 7200.1)])
def test_valid_physical_boundaries_retain_word_evidence(start, end):
    source = [{"start": start, "end": end, "text": "Speech",
               "_words": [{"start": start, "end": end, "word": "Speech"}]}]
    result, warnings, timed = enhancements._word_speaker_alignment(
        source, [{"start": start, "end": end, "speaker": "a"}])
    assert result == [{"start": start, "end": end, "text": "Speech", "speaker": "Speaker 1"}]
    assert timed == 1
    assert not warnings
