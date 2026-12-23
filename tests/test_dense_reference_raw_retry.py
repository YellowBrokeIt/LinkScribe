"""Actual archive replies from artifact 16496848876; replacement is synthetic."""
from copy import deepcopy
import json
from pathlib import Path

import pytest
import enhancements as ai
from test_translation_near_copy import install

FIXTURES = Path(__file__).parent / 'fixtures'
CAPTURE = json.loads((FIXTURES / 'reference_retry_2026_12_11.json').read_text(encoding='utf-8'))
CASE = next(c for c in json.loads((FIXTURES / 'translation_quality_cases.json').read_text(encoding='utf-8'))['cases']
            if c['id'] == CAPTURE['case_id'])
SOURCE = CASE['segments'][0]['text'].split('\n\n')[-1]
REFERENCE = CASE['reference_translations'][0].split('\n\n')[-1]
MASKED = SOURCE.replace('LA-27', '[[LSREF_A]]')
CORRECTED = REFERENCE.replace('LA-27', '[[LSREF_A]]')


# The raw capture now fails earlier on the recorded-media guard. Use the
# existing references for the earlier recording and charge errors only when testing
# later retry logic. Keep the raw capture and separate raw replay below.
REFERENCE_PARAGRAPHS = CASE["reference_translations"][0].split("\n\n")
REPLIES = [[REFERENCE_PARAGRAPHS[0]]] + CAPTURE["replies"][1:2] + [[REFERENCE_PARAGRAPHS[2]]] + CAPTURE["replies"][3:]


def test_unmodified_capture_rejected_at_first_recording_error(monkeypatch):
    source = deepcopy(CASE["segments"])
    calls = install(monkeypatch, CAPTURE["replies"])
    with pytest.raises(ai.EnhancementError, match="media recording into a printed copy"):
        ai.translate_segments(source, "el", "en")
    assert len(calls) == 1
    assert source == CASE["segments"]


def assert_retry(calls):
    assert len(calls) == len(REPLIES)
    assert calls[-1]['messages'][1] == {'role': 'user', 'content': MASKED}
    assert 'όχι JSON' in calls[-1]['messages'][0]['content']
    assert 'Copy each [[LSREF_...]] marker verbatim' in calls[-1]['messages'][0]['content']
    assert calls[-1]['response_schema'] == calls[-2]['response_schema']
    assert len(ai._translation_json([MASKED]).encode()) <= ai.MAX_JSON_TRANSLATION_INPUT_BYTES


def test_captured_copy_still_fails_without_extra_retry(monkeypatch):
    source = deepcopy(CASE['segments'])
    calls = install(monkeypatch, REPLIES)
    with pytest.raises(ai.EnhancementError, match='substantially unchanged'):
        ai.translate_segments(source, 'el', 'en')
    assert_retry(calls)
    assert source == CASE['segments']


@pytest.mark.parametrize('reply, error', [
    (CORRECTED.replace('[[LSREF_A]]', 'LA-27'), 'protected reference markers'),
    (CORRECTED.replace('16:30', '16:40'), 'numeric value'),
    (CORRECTED.replace('[[LSREF_A]]', '[[LSREF_A]] [[LSREF_A]]'), 'protected reference markers'),
])
def test_raw_retry_retains_admission(monkeypatch, reply, error):
    source = deepcopy(CASE['segments'])
    calls = install(monkeypatch, REPLIES[:-1] + [[reply]])
    with pytest.raises(ai.EnhancementError, match=error):
        ai.translate_segments(source, 'el', 'en')
    assert_retry(calls)
    assert source == CASE['segments']


def test_synthetic_final_reply_preserves_entire_source_and_reference(monkeypatch):
    source = deepcopy(CASE['segments'])
    calls = install(monkeypatch, REPLIES[:-1] + [[CORRECTED]])
    # The first, charge and final replies are reference-based; other intermediate
    # replies remain captured and unapproved. This verifies assembly, not model quality.
    result = ai.translate_segments(source, 'el', 'en')
    assert_retry(calls)
    assert source == CASE['segments']
    assert result[0]['text'].endswith(REFERENCE)
    assert {k:v for k,v in result[0].items() if k != 'text'} == {k:v for k,v in source[0].items() if k != 'text'}
