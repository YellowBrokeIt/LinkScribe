"""Actual 0996330 translation failure, artifact 16731473033; reference replies synthetic."""
from copy import deepcopy
import json
from pathlib import Path

import enhancements as ai
import pytest
from test_translation_near_copy import install, segments

FIXTURES = Path(__file__).parent / 'fixtures'
CAPTURE = json.loads((FIXTURES / 'spent_interview_actual_replies.json').read_text(encoding='utf-8'))
CASE = next(case for case in json.loads((FIXTURES / 'translation_quality_cases.json').read_text(encoding='utf-8'))['cases']
            if case['id'] == CAPTURE['case_id'])
PARAGRAPHS = CASE['segments'][0]['text'].split('\n\n')[:4]
REFERENCES = CASE['reference_translations'][0].split('\n\n')[:4]
REPLIES = CAPTURE['replies']
# Preserve the real failed responses. Later framing controls use explicit
# reference replacements for the earlier rejected count and completion inversions.
def _sentence_replies(text):
    parts = text.split('. ')
    return [part + '.' for part in parts[:-1]] + parts[-1:]


FRAMING_PREFIX = [[REFERENCES[0]]] + REPLIES[1:2] + [_sentence_replies(REFERENCES[1])] + REPLIES[3:4]
CORRECT = REFERENCES[-1].split('. ')
CORRECT = [part + '.' for part in CORRECT[:-1]] + CORRECT[-1:]
SOURCE = '\n\n'.join(PARAGRAPHS)


def test_raw_prefix_rejects_completed_action_inversion(monkeypatch):
    source = segments(SOURCE)
    before = deepcopy(source)
    calls = install(monkeypatch, [[REFERENCES[0]], REPLIES[1], _sentence_replies(REPLIES[2][0])])
    with pytest.raises(ai.EnhancementError, match='completed action into a decision'):
        ai.translate_segments(source, 'el', 'en')
    assert len(calls) == 3 and source == before


def test_raw_count_prefix_rejected_during_bounded_recovery(monkeypatch):
    source = segments(SOURCE)
    before = deepcopy(source)
    bad = _sentence_replies(REFERENCES[0])
    bad[0] = bad[0].replace("μέτρησε", "έλεγε")
    calls = install(monkeypatch, [REPLIES[0], bad])
    with pytest.raises(ai.EnhancementError, match='counting objects into a speech act'):
        ai.translate_segments(source, 'el', 'en')
    assert len(calls) == 2 and source == before


def test_corrected_prefix_and_alternative_framing(monkeypatch):
    # Two captured replies, two reference replacements and four reference
    # sentences. This isolates the later framing contract, not native quality.
    source = segments(SOURCE)
    before = deepcopy(source)
    calls = install(monkeypatch, FRAMING_PREFIX + [CORRECT])
    result = ai.translate_segments(source, 'el', 'en')
    assert source == before and len(calls) == 5
    # Preserve the raw inference reply and assert the source-bound spelling projection.
    assert result == segments('\n\n'.join([REFERENCES[0], REFERENCES[1], REPLIES[3][0], REFERENCES[-1]]).replace('Ελένι', 'Ελένη'))
    assert calls[-1]['response_schema']['properties']['translations']['minItems'] == 4
    assert calls[-1]['response_schema']['properties']['translations']['maxItems'] == 4
    payload = calls[-1]['messages'][1]['content'].split('JSON input: ', 1)[1]
    assert len(payload.encode()) <= ai.MAX_JSON_TRANSLATION_INPUT_BYTES
    assert ' '.join(x['text'] for x in json.loads(payload)) == PARAGRAPHS[-1]
    assert 'consecutive sentences of one paragraph' in calls[-1]['messages'][0]['content']


@pytest.mark.parametrize('bad', [
    REPLIES[-1],  # actual one-entry letter substitution
    CORRECT[:-1] + [CORRECT[-1].replace('συνέντευξη', 'επιστολή')],
    CORRECT[:-1] + [PARAGRAPHS[-1].split('. ')[-1]],
    CORRECT[:-1] + [''],
    CORRECT + ['Περιττή πρόταση.'],
])
def test_fail_closed_after_spent_retry(monkeypatch, bad):
    source = segments(SOURCE)
    before = deepcopy(source)
    calls = install(monkeypatch, FRAMING_PREFIX + [bad])
    with pytest.raises(ai.EnhancementError):
        ai.translate_segments(source, 'el', 'en')
    assert len(calls) == 5 and source == before


def test_no_change_when_retry_not_spent(monkeypatch):
    calls = install(monkeypatch, [[ref] for ref in REFERENCES])
    assert ai.translate_segments(segments(SOURCE), 'el', 'en') == segments('\n\n'.join(REFERENCES))
    assert len(calls) == 4
    assert calls[-1]['response_schema']['properties']['translations']['minItems'] == 1


def test_preserve_exact_sentence_separators(monkeypatch):
    source = SOURCE.replace('work. Maria', 'work.\t  Maria')
    calls = install(monkeypatch, FRAMING_PREFIX + [CORRECT])
    result = ai.translate_segments(segments(source), 'el', 'en')
    assert result[0]['text'].endswith(REFERENCES[-1].replace('ελέγχου. Η Μαρία', 'ελέγχου.\t  Η Μαρία'))
    assert len(calls) == 5


@pytest.mark.parametrize('text', [
    'The interview being released was approved.',
    'The interview being released was approved. Dr. Jones arrived.',
    'The interview being released was approved. She wrote a letter.',
    'The interview being released was approved. They read the notes.',
    'The interview being released was approved. They read 3 files.',
    'The interview being released was approved. They used LA-27.',
    'The interview being released was approved. Did she agree?',
    'The interview being released was approved. "Do not publish."',
    'The interview being released was approved. The interview being released was private.',
    'The room was ready. The door was open.',
])
def test_no_framing_for_ambiguous_or_unrelated_source(text):
    assert ai._spent_interview_sentence_parts(text, 'en', 'el') is None


def test_scope_and_budget(monkeypatch):
    assert ai._spent_interview_sentence_parts(PARAGRAPHS[-1], 'en', 'el') is not None
    assert ai._spent_interview_sentence_parts(PARAGRAPHS[-1], 'en', 'en') is None
    assert ai._spent_interview_sentence_parts(REFERENCES[-1], 'el', 'en') is None
    monkeypatch.setattr(ai, 'MAX_JSON_TRANSLATION_INPUT_BYTES', 100)
    assert ai._spent_interview_sentence_parts(PARAGRAPHS[-1], 'en', 'el') is None
