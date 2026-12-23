"""Actual dense recovery copied only the first source sentence; corrected replies synthetic."""
import json
from copy import deepcopy
from pathlib import Path
import re

import enhancements as ai
import pytest
from test_translation_near_copy import install, segments

FIXTURES = Path(__file__).parent / 'fixtures'
CAPTURE = json.loads((FIXTURES / 'dense_clipped_copy_20261217.json').read_text(encoding='utf-8'))
CASE = next(c for c in json.loads((FIXTURES / 'translation_quality_cases.json').read_text(encoding='utf-8'))['cases'] if c['id'] == CAPTURE['case_id'])
SOURCE = '\n\n'.join(CASE['segments'][0]['text'].split('\n\n')[:3])
# The captured first paragraph now fails the consent-relation guard. Keep
# the actual capture unchanged; use a reference prefix only for later controls.
FIRST_REFERENCE = CASE['reference_translations'][0].split('\n\n')[0]
ADMITTED_PREFIX = [[FIRST_REFERENCE], CAPTURE['replies'][1]]
CORE = SOURCE.split('\n\n')[1]
REFERENCE = CASE['reference_translations'][0].split('\n\n')[1]
THIRD_REFERENCE = CASE['reference_translations'][0].split('\n\n')[2]
PARTS = REFERENCE.split('. ')
PARTS = [p + '.' for p in PARTS[:-1]] + PARTS[-1:]


def test_clipped_recovery_cannot_save_copied_prefix(monkeypatch):
    source = segments(SOURCE)
    before = deepcopy(source)
    calls = install(monkeypatch, ADMITTED_PREFIX + CAPTURE['replies'][2:] + [[THIRD_REFERENCE]])
    with pytest.raises(ai.EnhancementError):
        ai.translate_segments(source, 'el', 'en')
    assert source == before and len(calls) == 3


def test_clip_uses_one_sentence_bound_recovery(monkeypatch):
    source = segments(SOURCE)
    before = deepcopy(source)
    calls = install(monkeypatch, ADMITTED_PREFIX + [PARTS, [THIRD_REFERENCE]])
    result = ai.translate_segments(source, 'el', 'en')
    assert result[0]['text'].split('\n\n')[1] == REFERENCE
    assert source == before and len(calls) == 4
    schema = calls[2]['response_schema']['properties']['translations']
    assert schema['minItems'] == schema['maxItems'] == 4
    entries = json.loads(calls[2]['messages'][-1]['content'].split('JSON input: ', 1)[1])
    assert ' '.join(x['text'] for x in entries) == CORE
    assert all(re.fullmatch(schema['items']['pattern'], p) for p in PARTS)
    assert not re.fullmatch(schema['items']['pattern'], CAPTURE['replies'][2][0])
    assert calls[2]['num_predict'] <= 2048


def test_original_capture_stops_at_earlier_consent_failure(monkeypatch):
    source = segments(SOURCE)
    before = deepcopy(source)
    calls = install(monkeypatch, CAPTURE['replies'])
    with pytest.raises(ai.EnhancementError):
        ai.translate_segments(source, 'el', 'en')
    assert source == before and len(calls) == 2
    assert json.loads(calls[0]['messages'][1]['content'].split('JSON input: ', 1)[1]) == json.loads(calls[1]['messages'][1]['content'].split('JSON input: ', 1)[1])


def test_short_truncated_copy_detected_independently():
    assert ai._near_copied_translation(CORE, CAPTURE['replies'][2][0], 'en', 'el')
    with pytest.raises(ai.EnhancementError, match='substantially unchanged'):
        ai._translation_result(segments(CORE), segments(CAPTURE['replies'][2][0]), 'en', 'el')


@pytest.mark.parametrize('bad', [PARTS[:1], PARTS[:3] + [CORE.split('. ')[-1]],
                                  PARTS[:3] + ['Το κείμ... (παράλειψη).']])
def test_bad_sentence_recovery_rejected_without_new_call(monkeypatch, bad):
    calls = install(monkeypatch, ADMITTED_PREFIX + [bad, [THIRD_REFERENCE]])
    with pytest.raises(ai.EnhancementError):
        ai.translate_segments(segments(SOURCE), 'el', 'en')
    assert len(calls) == 3


def test_short_truncated_copy_negative_controls():
    assert not ai._near_copied_translation(CORE, REFERENCE, 'en', 'el')
    assert not ai._near_copied_translation(CORE, 'Nikos brought the microphones on Tuesday', 'en', 'el')
    assert not ai._near_copied_translation(CORE, CAPTURE['replies'][2][0], None, 'el')
    assert not ai._near_copied_translation(CORE, CAPTURE['replies'][2][0] + ' Ο Νίκος έφυγε.', 'en', 'el')


def test_short_greek_suffix_copy_and_sentence_boundary():
    first = 'Η ομάδα ετοίμασε την αίθουσα και έλεγξε τις σημειώσεις πριν από τη συνάντηση.'
    last = 'Η Ελένη έφερε τα βιβλία και τα άφησε στο γραφείο πριν φύγει.'
    whole = first + ' ' + last
    assert ai._near_copied_translation(whole, last, 'el', 'en')
    assert ai._near_copied_translation(whole, first, 'el', 'en')
    assert not ai._near_copied_translation(whole, first[:-1], 'el', 'en')
    assert not ai._near_copied_translation(whole, 'Eleni left the books on the desk.', 'el', 'en')


def test_historical_single_entry_recovery_is_also_rejected(monkeypatch):
    old = json.loads((FIXTURES / 'spent_interview_actual_replies.json').read_text(encoding='utf-8'))
    calls = install(monkeypatch, [[FIRST_REFERENCE]] + old['replies'][1:3])
    with pytest.raises(ai.EnhancementError, match='complete sentences'):
        ai.translate_segments(segments(SOURCE), 'el', 'en')
    assert len(calls) == 3
