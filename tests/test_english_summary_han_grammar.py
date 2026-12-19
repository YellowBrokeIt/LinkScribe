"""Captured acc634a recovery response; grammar checks are not native inference."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re

import enhancements as e
import evaluate_summary_quality as qa
import pytest
from test_english_summary_fact_recovery import result

TITLE = 'Community Board-Game Day Planning'
REGULAR = ('Nadia opened the community board-game day planning meeting for neighbours seeking unfamiliar '
           'games with volunteer help. The event was proposed for East Hall on 14 September with 36 '
           'visitors, but the building manager had not confirmed the room or date. Harun checked venue '
           'and access; Erin managed budget and receipts; Celeste reviewed volunteer instructions. '
           'None of the assignments transferred ownership of borrowed box')
FACTS = [
    'Nadia proposed using East Hall on 14 September for 36 visitors, but the building manager had not confirmed the room or date.',
    'Harun handles venue checks, Erin manages the budget with receipts, and Celeste reviews volunteer instructions; borrowed games must be re.',
    'The club set a €180 spending limit, with a preliminary estimate of €146.20, but no payment had been made and Erin requires approval for额外.',
]
OLD_PATTERN = r'^(.{1,136}|[^;\n]{137})[.!?]$'
HASHES = ['0df696d1eb26911fe82c7efb924cede7b74f653e756ac8139a184e2698590e36',
          'eafa4b92f0db8103212eb6a5b6312a1f39e14cb7a5aa80be1e89529e2b6a2358']


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(',', ':')).encode()).hexdigest()


@pytest.mark.parametrize('chapter', [True, False])
@pytest.mark.parametrize('source', ['English and Ελληνικά.', 'A €180 limit and café.', 'Name 㐀.', 'Name 李明.', 'Name 神.'])
def test_source_scoped_grammar(chapter, source):
    schema = e._english_fact_note_schema(include_chapter=chapter, source_text=source)
    assert schema == qa.expected_english_fact_schema('map' if chapter else 'reduce', source)
    pattern = schema['properties']['notes']['items']['pattern']
    assert schema['properties']['notes']['items']['maxLength'] == 138
    assert bool(re.fullmatch(pattern, 'Extra 额外.')) == source.startswith('Name')
    assert re.fullmatch(pattern, 'Café €180, Ελληνικά and “names”.')
    assert re.fullmatch(pattern, 'x' * 137 + '.')
    assert not re.fullmatch(pattern, 'x;' + 'x' * 135 + '.')
    assert not re.fullmatch(pattern, 'Unfinished')
    assert not re.fullmatch(pattern, 'Line one\nLine two.')
    if source.startswith('Name'):
        assert pattern == OLD_PATTERN
        # Native generation leaves known multilingual source possible;
        # independent admission still rejects unrelated Han words.
        with pytest.raises(e.EnhancementError, match='unexpected writing system'):
            e._check_summary_scripts(source, {'notes': ['Extra 额外.']})


def test_captured_request_replay_blocks_han_but_does_not_consume_bad_reply(monkeypatch):
    cases = json.loads((Path(__file__).parent / 'fixtures/summary_quality_cases.json').read_text(encoding='utf-8'))['cases']
    source = deepcopy(next(c for c in cases if c['id'] == 'summary-long-en-board-game-day')['segments'])
    before = deepcopy(source)
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', 'qwen3:4b')
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_SUMMARY_MODEL', raising=False)
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_THREADS', '4')
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_RETAIN_MODELS', raising=False)
    seen = []

    def transport(path, request, *, timeout):
        assert path == '/api/chat'
        if e.is_ollama_control_request(request):
            seen.append('unload')
            return {'done': True, 'done_reason': 'unload'}
        i = len(seen)
        assert i < 2 and timeout == 240
        previous = deepcopy(request)
        if i == 1:
            pattern = request['format']['properties']['notes']['items']['pattern']
            assert all(re.fullmatch(OLD_PATTERN, fact) for fact in FACTS)
            assert [bool(re.fullmatch(pattern, fact)) for fact in FACTS] == [True, True, False]
            previous['format']['properties']['notes']['items']['pattern'] = OLD_PATTERN
        assert digest(previous) == HASHES[i]
        seen.append('map')
        # Deliberately replay the exact old reply as if the runtime ignored grammar.
        return result(notes=REGULAR if i == 0 else FACTS, chapter_title=TITLE)

    monkeypatch.setattr(e, 'local_ollama_json', transport)
    with pytest.raises(e.EnhancementError, match='unexpected writing system'):
        e.summarize_segments(source, 'en')
    assert source == before and seen == ['map', 'map', 'unload']
