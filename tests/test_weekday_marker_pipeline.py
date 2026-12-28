"""Replay the retained real first response with controlled retry variations."""
from copy import deepcopy

import pytest
import enhancements as ai
from test_translation_weekday_markers import ACTUAL_SOURCE, ACTUAL_BAD, MARKED, CORRECTED
from test_translation_near_copy import install, segments


@pytest.mark.parametrize('bad', [
    MARKED.replace('[[LSDAY_A]]', '[[LSDAY_A]][[LSDAY_B]]').replace('The [[LSDAY_B]] meeting', 'The meeting'),
    MARKED.replace('[[LSDAY_A]]', '[[[LSDAY_A]]]'),
    MARKED.replace('[[LSDAY_B]]', '[[LSDAY_B]]\u0301'),
])
def test_malformed_retry_does_not_complete_translation(monkeypatch, bad):
    original = segments(ACTUAL_SOURCE)
    before = deepcopy(original)
    calls = install(monkeypatch, [[ACTUAL_BAD], [bad]])
    with pytest.raises(ai.EnhancementError, match='named weekday markers'):
        ai.translate_segments(original, 'en', 'el')
    assert original == before
    assert len(calls) == 2


def test_valid_retry_preserves_source_and_segment_metadata(monkeypatch):
    original = segments(ACTUAL_SOURCE)
    before = deepcopy(original)
    calls = install(monkeypatch, [[ACTUAL_BAD], [MARKED]])
    assert ai.translate_segments(original, 'en', 'el') == segments(CORRECTED)
    assert original == before
    assert len(calls) == 2
