"""Actual f27b2dc timeout replay; candidate completion is synthetic."""
from copy import deepcopy
import json
from pathlib import Path

import enhancements as ai
import pytest
from test_translation_near_copy import install, segments

FIXTURES = Path(__file__).parent / 'fixtures'
CAPTURE = json.loads((FIXTURES / 'spent_plain_paragraph_timeout.json').read_text(encoding='utf-8'))
CASE = next(case for case in json.loads((FIXTURES / 'translation_quality_cases.json').read_text(encoding='utf-8'))['cases']
            if case['id'] == CAPTURE['case_id'])
PARAGRAPHS = CASE['segments'][0]['text'].split('\n\n')[:6]
REFERENCES = CASE['reference_translations'][0].split('\n\n')[:6]
REFERENCE = REFERENCES[5]
# Keep the raw timeout capture intact; isolate the later framing contract
# using a reference for the earlier completed-action inversion.
def _sentence_replies(text):
    parts = text.split('. ')
    return [part + '.' for part in parts[:-1]] + parts[-1:]


# The newly rejected first paragraph is replaced only in the synthetic
# controls that isolate later framing; raw capture is unchanged.
ADMITTED_PREFIX = [[REFERENCES[0]], CAPTURE['replies'][1]]
FRAMING_PREFIX = ADMITTED_PREFIX + [_sentence_replies(REFERENCES[1])] + [[REFERENCES[2]]] + CAPTURE['replies'][4:]
CORRECT = REFERENCE.split('. ')
CORRECT = [part + '.' for part in CORRECT[:-1]] + CORRECT[-1:]
SOURCE = '\n\n'.join(PARAGRAPHS)


def test_raw_prefix_stops_before_later_timeout(monkeypatch):
    source = segments(SOURCE)
    before = deepcopy(source)
    calls = install(monkeypatch, CAPTURE['replies'])
    with pytest.raises(ai.EnhancementError):
        ai.translate_segments(source, 'el', 'en')
    assert len(calls) == 2 and source == before
    assert calls[0]['messages'][1] == calls[1]['messages'][1]


def test_admitted_prefix_rejects_completed_action_inversion(monkeypatch):
    source = segments(SOURCE)
    before = deepcopy(source)
    calls = install(monkeypatch, ADMITTED_PREFIX + [_sentence_replies(CAPTURE['replies'][2][0])])
    with pytest.raises(ai.EnhancementError, match='completed action into a decision'):
        ai.translate_segments(source, 'el', 'en')
    assert len(calls) == 3 and source == before


def test_corrected_prefix_and_single_framed_request(monkeypatch):
    source = segments(SOURCE)
    before = deepcopy(source)
    # Three earlier replies are reference replacements; the final reply is
    # also synthetic. Reproduce the deadline for the old request shape.
    calls = install(monkeypatch, FRAMING_PREFIX + [CORRECT])
    respond = ai._ollama
    def replay(payload):
        if len(calls) == len(CAPTURE['replies']):
            entries = json.loads(payload['messages'][1]['content'].split('JSON input: ', 1)[1])
            if len(entries) == 1:
                raise ai.EnhancementError('Local Ollama did not finish within 240 seconds.')
        return respond(payload)
    monkeypatch.setattr(ai, '_ollama', replay)
    result = ai.translate_segments(source, 'el', 'en')
    assert source == before and len(calls) == len(CAPTURE['replies']) + 1
    assert result[0]['text'].endswith(REFERENCE)
    assert {k: v for k, v in result[0].items() if k != 'text'} == {k: v for k, v in source[0].items() if k != 'text'}
    payload = calls[-1]
    parts = json.loads(payload['messages'][1]['content'].split('JSON input: ', 1)[1])
    assert ' '.join(x['text'] for x in parts) == PARAGRAPHS[-1]
    assert len(parts) == 4 and len(ai._translation_json([x['text'] for x in parts]).encode()) <= ai.MAX_JSON_TRANSLATION_INPUT_BYTES
    assert 768 <= payload['num_predict'] < 1440
    spec = payload['response_schema']['properties']['translations']
    assert spec['minItems'] == spec['maxItems'] == len(parts)
    assert 'pattern' in spec['items']


@pytest.mark.parametrize('bad', [CORRECT[:-1], CORRECT[:-1] + [''],
                                 CORRECT[:-1] + [CORRECT[-1][:-1] + '...'],
                                 CORRECT[:-1] + [PARAGRAPHS[-1].split('. ')[-1]],
                                 CORRECT + ['Περιττή πρόταση.']])
def test_bad_frame_fails_without_extra_retry(monkeypatch, bad):
    source = segments(SOURCE)
    before = deepcopy(source)
    calls = install(monkeypatch, FRAMING_PREFIX + [bad])
    with pytest.raises(ai.EnhancementError):
        ai.translate_segments(source, 'el', 'en')
    assert source == before and len(calls) == len(CAPTURE['replies']) + 1


@pytest.mark.parametrize('text', [
    'The speaker said "Hello." They left.', 'The speaker said \'Hello.\' They left.',
    'The speaker said ‘Hello.’ They left.', 'The speaker said hello. Did they leave?',
    'The speaker said hello. Dr. Jones left.', 'The speaker said hello. They left 2 files.',
    'The speaker said hello. They left LA-27.', 'The speaker said hello... They left.',
    'The speaker said hello. They left [[ID]].', 'The speaker said hello.\nThey left.',
])
def test_ambiguous_prose_retains_old_path(text):
    assert ai._spent_plain_sentence_parts(text, 'en', 'el') is None


@pytest.mark.parametrize('apostrophe', ["'", '’'])
def test_internal_punctuation_and_exact_separators(apostrophe):
    text = f'The speaker{apostrophe}s notes were ready; they were checked.\t  They didn{apostrophe}t leave.'
    parts, separators = ai._spent_plain_sentence_parts(text, 'en', 'el')
    assert parts[0] + separators[0] + parts[1] == text
    assert separators == ['\t  ']
    assert ai._spent_plain_sentence_parts(text, 'el', 'en') is None


def test_no_new_frame_when_retry_unused(monkeypatch):
    references = CASE['reference_translations'][0].split('\n\n')[:6]
    calls = install(monkeypatch, [[ref] for ref in references])
    source = segments(SOURCE)
    ai.translate_segments(source, 'el', 'en')
    assert all('num_predict' not in call for call in calls)
    assert len(calls) == 6
    assert all(call['response_schema']['properties']['translations']['minItems'] == 1 for call in calls)
