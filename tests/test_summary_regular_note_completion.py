"""A normal 420-character JSON stop is not proof of a complete note."""
from copy import deepcopy
import json
from pathlib import Path
import sys

import pytest
import enhancements as e

sys.path.insert(0, str(Path(__file__).parent))
import evaluate_summary_quality as qa


def note_ending(tail):
    return 'A source fact. ' + 'x' * (420 - len('A source fact. ') - len(tail)) + tail


@pytest.mark.parametrize('tail', [' and', ' for ', ',', ' printed材料', ' ακόμη λεζ'])
def test_regular_cap_incomplete_notes_fail_closed(tail):
    with pytest.raises(e.EnhancementError, match='possibly truncated summary notes'):
        e._summary_note({'notes': note_ending(tail)}, e.MAX_SUMMARY_NOTE_BYTES)


@pytest.mark.parametrize('tail', ['.', '»;', '?”', '。', '！', '…', '.)  '])
def test_complete_exact_cap_is_admitted(tail):
    value = note_ending(tail)
    assert e._summary_note({'notes': value}, e.MAX_SUMMARY_NOTE_BYTES) == value.strip()


def test_short_note_without_punctuation_remains_admitted():
    assert e._summary_note({'notes': 'Pending decision'}, e.MAX_SUMMARY_NOTE_BYTES) == 'Pending decision'


def test_capped_map_never_reaches_synthesis(monkeypatch):
    calls = []
    def respond(payload):
        calls.append(deepcopy(payload))
        return {'notes': note_ending(' and'), 'chapter_title': 'Planning'}
    monkeypatch.setattr(e, '_ollama', respond)
    source = [{'start': i * 10, 'text': 'Original source. ' * 135} for i in range(3)]
    original = deepcopy(source)
    with pytest.raises(e.EnhancementError, match='valid structured summary notes'):
        e.summarize_segments(source, 'en')
    assert len(calls) == 2
    assert calls[0]['messages'][1] == calls[1]['messages'][1]
    assert calls[1]['response_schema']['properties']['notes']['type'] == 'array'
    assert source == original


def test_independent_replay_rejects_regular_capped_note():
    chunks = [[{'start': 0, 'text': 'First.'}], [{'start': 1, 'text': 'Second.'}]]
    def replay(note):
        notes = [note, 'Second note.']
        maps = [{'phase': 'map', 'response_evidence_available': True,
                 'request': {'messages': [{'content': qa.expected_source_request(group)}],
                             'format': {'properties': {'notes': {'maxLength': 420}}}},
                 'response_json': {'done': True, 'done_reason': 'stop',
                                   'message': {'content': json.dumps({'notes': value})}}}
                for group, value in zip(chunks, notes)]
        return maps + [{'phase': 'synthesis', 'request': {'messages': [{'content':
            '\n\n'.join(notes) + '\n\n[Original closing transcript excerpt]\n[1.0s] Second.'}]}}]
    assert not qa.synthesis_inputs_preserved(chunks, replay(note_ending(' and')))
    assert qa.synthesis_inputs_preserved(chunks, replay(note_ending('.')))
