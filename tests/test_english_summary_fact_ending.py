"""Exact d8a961d long-English replay; no new model inference."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re

import enhancements as e
import evaluate_summary_quality as qa
import pytest
from test_english_summary_fact_recovery import result

PATTERN = r"^(.{1,136}|[^;\n]{137})[.!?]$"
EVENTS = [('inference', '0df696d1eb26911fe82c7efb924cede7b74f653e756ac8139a184e2698590e36', {'notes': 'Nadia opened the community board-game day planning meeting for neighbours seeking unfamiliar games with volunteer help. The event was proposed for East Hall on 14 September with 36 visitors, but the building manager had not confirmed the room or date. Harun checked venue and access, Erin managed budget and receipts, Celeste reviewed volunteer instructions, and Nadia coordinated public announcement. None of the tasks,', 'chapter_title': 'Community Board-Game Day Planning'}), ('inference', '02e82085e23a86bba659da3f0680a0bddb3d4d5ef72b8e95bdfa76d1048b7f7b', {'notes': ['Nadia proposed East Hall on 14 September for 36 visitors but details are provisional due to unconfirmed building manager.', 'Harun handles venue checks, Erin manages budget with receipts, Celeste reviews volunteer instructions, none transfer borrowed game rights.', 'Club must return borrowed game boxes with pieces and instructions, no ownership transfer for borrowed games.'], 'chapter_title': 'Community Board-Game Day Planning'}), ('control', '93b899afaf36da56e92d7cd0da155724b0a3c259fc68d477e90a9f197006edce', None), ('inference', 'cf312665e083a1c3231596ea19f6f8c0d97b605c969e12024e27aab238caaa48', {'notes': ['Several neighbours had offered to lend games with boxes containing many small pieces.', 'Volunteers would count pieces when accepting and returning loans to verify contents.', "Photographs could help check contents but wouldn't prove missing pieces were lost during the event."], 'chapter_title': 'Game Lending Verification Process'}), ('inference', 'ede2827797f4369203e724df2f0b9c2787ed84babee45f4e465531f4c167141c', {'notes': ['The briefing explained welcoming unfamiliar visitors through instruction or demonstration with spare pieces.', 'Volunteers must request permission before handling visitor cards or moving pieces on their behalf.', 'The goal was to assist without dictating gameplay, preserving individual player choices.'], 'chapter_title': 'Welcome Protocols and Player Autonomy'}), ('control', '93b899afaf36da56e92d7cd0da155724b0a3c259fc68d477e90a9f197006edce', None), ('inference', 'a09e9485e8b6bc09d94ce58ed1463fbbd91c285c96dc4159840c84bc1b6852d1', {'notes': ['The event has no entry fee but allows visitors to bring their own refreshments', 'Organisers did not decide to collect a donation at the door', "Future fundraising events require separate announcements and accounting arrangements per Erin's statement"], 'chapter_title': 'Event Financials and Venue Constraints'}), ('control', '93b899afaf36da56e92d7cd0da155724b0a3c259fc68d477e90a9f197006edce', None)]


def digest(request):
    return hashlib.sha256(json.dumps(request, ensure_ascii=False, sort_keys=True,
                                     separators=(',', ':')).encode()).hexdigest()


@pytest.mark.parametrize('chapter', [True, False])
def test_model_schema_requires_bounded_terminal_punctuation(chapter):
    schema = e._english_fact_note_schema(include_chapter=chapter)
    assert schema == qa.expected_english_fact_schema('map' if chapter else 'reduce')
    items = schema['properties']['notes']['items']
    assert items['maxLength'] == 138 and items['pattern'] == PATTERN
    for text in ['A fact.', 'A question?', 'A warning!', 'x' * 137 + '.']:
        assert re.fullmatch(items['pattern'], text)
    for text in ['', '.', 'Unfinished and', 'x' * 138 + '.', 'Line one\nLine two.']:
        assert not re.fullmatch(items['pattern'], text)
    for note in EVENTS[-2][2]['notes']:
        assert len(note) < 138
        assert not re.fullmatch(items['pattern'], note)


def test_exact_parent_requests_except_schema_and_no_silent_punctuation_repair(monkeypatch):
    cases = json.loads((Path(__file__).parent / 'fixtures/summary_quality_cases.json').read_text(encoding='utf-8'))['cases']
    source = deepcopy(next(c for c in cases if c['id'] == 'summary-long-en-board-game-day')['segments'])
    original = deepcopy(source)
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', 'qwen3:4b')
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_SUMMARY_MODEL', raising=False)
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_THREADS', '4')
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_RETAIN_MODELS', raising=False)
    seen = []

    def transport(path, request, *, timeout):
        kind, expected, reply = EVENTS[len(seen)]
        assert path == '/api/chat'
        assert e.is_ollama_control_request(request) == (kind == 'control')
        old = deepcopy(request)
        if kind == 'inference' and isinstance(reply['notes'], list):
            assert old['format']['properties']['notes']['items'].pop('pattern') == qa.expected_english_fact_schema('map', request['messages'][-1]['content'])['properties']['notes']['items']['pattern']
        assert digest(old) == expected
        seen.append(kind)
        if kind == 'control':
            return {'done': True, 'done_reason': 'unload'}
        return result(**reply)

    monkeypatch.setattr(e, 'local_ollama_json', transport)
    with pytest.raises(e.EnhancementError, match='complete structured summary notes'):
        e.summarize_segments(source, 'en')
    assert seen == [event[0] for event in EVENTS]
    assert source == original
