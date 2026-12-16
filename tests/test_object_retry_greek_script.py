"""Frozen real model failure; corrected replies are synthetic controls."""
import json
import re
from copy import deepcopy
from pathlib import Path
import pytest
import enhancements as ai
from test_translation_near_copy import install
from test_translation_action_object_conflicts import FOLDER_GOOD

CAPTURE = json.loads((Path(__file__).parent / 'fixtures/object_retry_2026_12_16.json').read_text())
FIRST, BAD = [entry['reply']['translations'] for entry in CAPTURE['requests']]


def test_actual_copied_retry_rejected_and_schema_changed_only(monkeypatch):
    calls = install(monkeypatch, [FIRST, BAD])
    original = deepcopy(CAPTURE['segments'])
    source = deepcopy(original)
    with pytest.raises(ai.EnhancementError, match='source-language prose unchanged'):
        ai.translate_segments(source, 'el', 'en')
    assert source == original and len(calls) == 2
    for actual, recorded in zip(calls, CAPTURE['requests']):
        assert actual['messages'] == recorded['request']['messages']
        schema = deepcopy(actual['response_schema'])
        if actual is calls[1]:
            pattern = schema['properties']['translations']['items'].pop('pattern')
            assert all(not re.fullmatch(pattern, text) for text in BAD)
            assert all(re.fullmatch(pattern, text) for text in FOLDER_GOOD[:2])
            assert re.fullmatch(pattern, 'Elena βρήκε τον φάκελο.')
        assert schema == recorded['request']['format']


def test_corrected_reply_preserves_neighbor_metadata_and_source(monkeypatch):
    calls = install(monkeypatch, [FIRST, FOLDER_GOOD[:2]])
    source = deepcopy(CAPTURE['segments'])
    before = deepcopy(source)
    result = ai.translate_segments(source, 'el', 'en')
    assert source == before and len(calls) == 2
    assert result == [dict(seg, text=text) for seg, text in zip(before, [*FOLDER_GOOD[:2], FIRST[2]])]


def test_single_entry_repair_keeps_original_schema(monkeypatch):
    source = deepcopy(CAPTURE['segments'])
    initial = [FIRST[0], *FOLDER_GOOD[1:]]
    calls = install(monkeypatch, [initial, [FOLDER_GOOD[0]]])
    ai.translate_segments(source, 'el', 'en')
    assert len(calls) == 2
    assert calls[1]['response_schema']['properties']['translations']['items'] == {'type': 'string'}


def test_corrected_script_still_rejects_bad_object(monkeypatch):
    calls = install(monkeypatch, [FIRST, FIRST[:2]])
    with pytest.raises(ai.EnhancementError, match='object color|folder into an optical lens'):
        ai.translate_segments(deepcopy(CAPTURE['segments']), 'el', 'en')
    assert len(calls) == 2
