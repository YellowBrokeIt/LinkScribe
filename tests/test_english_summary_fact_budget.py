"""Replay the actual structured retry that clipped two independent facts."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

import enhancements as e
import evaluate_summary_quality as qa
import pytest
from test_english_summary_fact_recovery import ACTUAL_NOTE, ACTUAL_TITLE, REQUEST_HASH, result

OLD_GUIDANCE = (
    'each at most 138 characters. Use short wording; do not copy the opening or fill a character quota. '
)
NEW_GUIDANCE = (
    'Aim for 8 to 12 words per sentence. Express one main fact per item, with any essential condition '
    'or negation. Do not pack a list of unrelated actions into a sentence or append another fact with a semicolon. '
    'Use another item for another fact; omit lower-priority background, not the end of a sentence. '
)
ACTUAL_FACTS = [
    "Nadia proposed East Hall on 14 September for 36 visitors, but building manager hasn't confirmed room or date.",
    'Harun checks venue, Erin handles budget/receipts, Celeste reviews volunteer instructions; borrowed games must be returned with pieces and ',
    'Team set €180 spending limit; preliminary estimate €146.20 unaccepted, no payments made; Erin requires approval for extra purchases under ',
]
OLD_RETRY_HASH = 'ba9785e443483b03ef3b40a637020a7dfc373788220ab83d0320ecb4aed54839'


def digest(request):
    return hashlib.sha256(json.dumps(request, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


@pytest.mark.parametrize('chapter', [True, False])
def test_structured_prompt_aims_below_unchanged_hard_cap(chapter):
    prompt = e._english_fact_note_prompt(include_chapter=chapter)
    assert NEW_GUIDANCE in prompt and OLD_GUIDANCE not in prompt
    assert prompt == qa.expected_english_fact_prompt('map' if chapter else 'reduce')
    assert e._english_fact_note_schema(include_chapter=chapter)['properties']['notes']['items']['maxLength'] == 138


def test_retained_actual_retry_still_fails_without_extra_calls(monkeypatch):
    cases = json.loads((Path(__file__).parent / 'fixtures/summary_quality_cases.json').read_text(encoding='utf-8'))['cases']
    source = deepcopy(next(c for c in cases if c['id'] == 'summary-long-en-board-game-day')['segments'])
    original = deepcopy(source)
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', 'qwen3:4b')
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_SUMMARY_MODEL', raising=False)
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_THREADS', '4')
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_RETAIN_MODELS', raising=False)
    requests = []

    def transport(path, request, *, timeout):
        if e.is_ollama_control_request(request):
            requests.append('unload')
            return {'done': True, 'done_reason': 'unload'}
        requests.append(deepcopy(request))
        if len(requests) == 1:
            assert digest(request) == REQUEST_HASH
            return result(notes=ACTUAL_NOTE, chapter_title=ACTUAL_TITLE)
        assert len(requests) == 2
        prior = deepcopy(request)
        system = prior['messages'][0]['content']
        assert NEW_GUIDANCE in system
        prior['messages'][0]['content'] = system.replace(NEW_GUIDANCE, OLD_GUIDANCE)
        del prior['format']['properties']['notes']['items']['pattern']
        assert digest(prior) == OLD_RETRY_HASH
        assert [len(x) for x in ACTUAL_FACTS] == [109, 138, 138]
        return result(notes=ACTUAL_FACTS, chapter_title=ACTUAL_TITLE)

    monkeypatch.setattr(e, 'local_ollama_json', transport)
    with pytest.raises(e.EnhancementError, match='complete structured summary notes'):
        e.summarize_segments(source, 'en')
    assert len(requests) == 3 and requests[-1] == 'unload'
    assert source == original
