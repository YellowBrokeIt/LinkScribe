"""Replay exact native cap-saturated English notes, not fresh inference."""
from copy import deepcopy
import hashlib
import json
import re
from pathlib import Path

import enhancements as e
import evaluate_summary_quality as qa
import pytest
from test_english_summary_fact_recovery import result

# Native run 48911668633, artifact 16589371045, first two map events.
REGULAR = ('Nadia opened the community board-game day planning meeting for neighbours seeking unfamiliar '
           'games with volunteer help. The event was proposed for East Hall on 14 September with 36 '
           'visitors, but the building manager had not confirmed the room or date. Harun checked venue '
           'and access; Erin managed budget and receipts; Celeste reviewed volunteer instructions. '
           'None of the assignments transferred ownership of borrowed box')
FACTS = [
    'Nadia proposed using East Hall on 14 September for 36 visitors, but the building manager had not confirmed the room or date.',
    'Harun handles venue checks, Erin manages the budget with receipts, and Celeste reviews volunteer instructions; borrowed games must be rep.',
    'The club set a €180 spending limit, with a preliminary estimate of €146.20 unaccepted and no payments made; Erin requires approval for额外p.',
]
TITLE = 'Community Board-Game Day Planning'
HASHES = ['0df696d1eb26911fe82c7efb924cede7b74f653e756ac8139a184e2698590e36',
          'bb13ea4f70e9320393675532341b8bc34a620c6054b40703d3bb902a2a24af04']


def digest(request):
    return hashlib.sha256(json.dumps(request, ensure_ascii=False, sort_keys=True,
                                     separators=(',', ':')).encode()).hexdigest()


@pytest.mark.parametrize('notes', [FACTS, FACTS[:2], [FACTS[1]]])
def test_exact_native_saturation_rejected_before_synthesis(monkeypatch, notes):
    cases = json.loads((Path(__file__).parent / 'fixtures/summary_quality_cases.json').read_text(encoding='utf-8'))['cases']
    source = deepcopy(next(c for c in cases if c['id'] == 'summary-long-en-board-game-day')['segments'])
    before = deepcopy(source)
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', 'qwen3:4b')
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_SUMMARY_MODEL', raising=False)
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_THREADS', '4')
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_RETAIN_MODELS', raising=False)
    events = []

    def transport(path, request, *, timeout):
        control = e.is_ollama_control_request(request)
        if control:
            events.append('unload')
            return {'done': True, 'done_reason': 'unload'}
        i = len(events)
        assert i < 2
        prior = deepcopy(request)
        if i == 1:
            items = prior['format']['properties']['notes']['items']
            assert items['pattern'] == qa.expected_english_fact_schema('map', request['messages'][-1]['content'])['properties']['notes']['items']['pattern']
            items['pattern'] = r'^.{1,137}[.!?]$'
        assert digest(prior) == HASHES[i]
        response = result(notes=REGULAR if i == 0 else notes, chapter_title=TITLE)
        events.append({'phase': 'map', 'request': deepcopy(request),
                       'response_json': response, 'response_evidence_available': True})
        return response

    monkeypatch.setattr(e, 'local_ollama_json', transport)
    assert len(REGULAR) == 420 and list(map(len, FACTS)) == [124, 138, 138]
    with pytest.raises(e.EnhancementError, match='fact reached the character limit|unexpected writing system'):
        e.summarize_segments(source, 'en')
    assert source == before and len(events) == 3 and events[-1] == 'unload'
    with pytest.raises(ValueError, match='Incomplete structured fact'):
        qa.observed_english_fact_note(events[1])


@pytest.mark.parametrize('chapter', [True, False])
@pytest.mark.parametrize('length', [136, 137, 138])
@pytest.mark.parametrize('packed', [False, True])
def test_complete_boundary_and_independent_evaluator(chapter, length, packed):
    # Synthetic boundary control, not a language-quality claim.
    fact = ('x; ' if packed else 'xxx') + 'x' * (length - 4) + '.'
    fields = {'notes': [fact], **({'chapter_title': TITLE} if chapter else {})}
    phase = 'map' if chapter else 'reduce'
    event = {'phase': phase, 'request': {'format': qa.expected_english_fact_schema(phase, 'Source.'),
             'options': {'num_predict': 384}, 'messages': [
                 {'role': 'system', 'content': qa.expected_english_fact_prompt(phase)},
                 {'role': 'user', 'content': 'Source.'}]},
             'response_json': result(**fields), 'response_evidence_available': True}
    if length == 138 and packed:
        with pytest.raises(e.EnhancementError, match='fact reached the character limit'):
            e._english_fact_note(fields, include_chapter=chapter)
        with pytest.raises(ValueError, match='Incomplete structured fact'):
            qa.observed_english_fact_note(event)
    else:
        assert e._english_fact_note(fields, include_chapter=chapter)['notes'] == fact
        assert qa.observed_english_fact_note(event) == fact


@pytest.mark.parametrize('chapter', [True, False])
def test_native_schema_blocks_observed_saturation_without_reducing_fact_capacity(chapter):
    # Same actual reply reproduced at 07e9332 (artifact 16699973920).
    # The old schema admitted both cap-saturated malformed facts. The new
    # native request excludes them, without accepting or repairing the reply.
    schema = e._english_fact_note_schema(include_chapter=chapter)
    assert schema == qa.expected_english_fact_schema('map' if chapter else 'reduce')
    items = schema['properties']['notes']['items']
    pattern = items['pattern']
    assert items['maxLength'] == 138
    assert all(re.fullmatch(r'^.{1,137}[.!?]$', fact) for fact in FACTS)
    assert [bool(re.fullmatch(pattern, fact)) for fact in FACTS] == [True, False, False]
    for length in range(2, 139):
        for punctuation in '.!?':
            plain = 'x' * (length - 1) + punctuation
            assert re.fullmatch(pattern, plain)
            if length >= 3:
                packed = 'x;' + 'x' * (length - 3) + punctuation
                assert bool(re.fullmatch(pattern, packed)) == (length < 138)
    assert not re.fullmatch(pattern, 'x' * 138 + '.')
    assert not re.fullmatch(pattern, 'Unfinished and')
    assert not re.fullmatch(pattern, 'Line one\nLine two.')
