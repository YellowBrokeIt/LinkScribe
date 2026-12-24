"""Source-local script admission for every generated summary text field."""
from copy import deepcopy
import json

import enhancements as e
import evaluate_summary_quality as qa
import pytest

# Actual structured-map corruption from 3258f90, artifact 16441825408.
BAD = 'The club set a €180 spending limit, with a preliminary estimate of €146.20 unaccepted and no payments made; Erin requires approval for额外p.'


def event(source, fields):
    return {'request': {'messages': [{'role': 'user', 'content': source}]},
            'response_json': {'done': True, 'done_reason': 'stop',
                              'message': {'content': json.dumps(fields)}}}


@pytest.mark.parametrize('field,value', [
    ('notes', BAD), ('notes', ['Valid fact.', BAD]),
    ('chapter_title', 'Budget 额外p'), ('summary', BAD),
    ('key_points', ['Valid fact.', BAD]), ('sentences', [BAD]),
])
def test_new_script_rejected_in_each_generated_field(field, value):
    source = 'Erin discussed the €180 limit and the €146.20 estimate.'
    fields = {field: value}
    with pytest.raises(e.EnhancementError, match='unexpected writing system'):
        e._check_summary_scripts(source, fields)
    assert not qa.summary_response_scripts_preserved(event(source, fields))


@pytest.mark.parametrize('source,result,accepted', [
    ('Η Μαρία spoke about Bitcoin.', 'Η Μαρία discussed Bitcoin.', True),
    ('The name 李明 was read aloud.', 'The name 李明 was read.', True),
    ('The name 李明 was read aloud.', 'The name 李 was read.', False),
    ('The name 李明 was read aloud.', 'The name 李明p was read.', False),
    ('The name \ufb8e was read aloud.', 'The name ک was read.', True),
    ('The notation was discussed.', 'ℵ and ℶ are notation.', True),
    ('The name was discussed.', 'A nameʼs spelling.', True),
    ('The result was discussed.', 'Новый результат.', False),
])
def test_source_local_complete_runs_and_compatibility(source, result, accepted):
    fields = {'summary': result, 'key_points': [result], 'key_point_indices': [1]}
    if accepted:
        e._check_summary_scripts(source, fields)
    else:
        with pytest.raises(e.EnhancementError, match='unexpected writing system'):
            e._check_summary_scripts(source, fields)
    assert qa.summary_response_scripts_preserved(event(source, fields)) == accepted


@pytest.mark.parametrize('language,text,reply,accepted', [
    ('en', 'Erin discussed the budget.', {'summary': BAD, 'key_points': ['Budget discussed.'], 'chapter_title': 'Budget'}, False),
    ('el', 'Η Μαρία συζήτησε τον προϋπολογισμό.', {'summary': 'Η Μαρία συζήτησε 额外p.', 'key_points': ['Προϋπολογισμός.'], 'chapter_title': 'Συζήτηση'}, False),
    ('ja', '予算について話しました。', {'summary': '予算について話しました。', 'key_points': ['予算。'], 'chapter_title': '予算'}, True),
    ('en', 'Erin discussed 李明.', {'summary': 'Erin discussed 李明.', 'key_points': ['Discussion.'], 'chapter_title': 'Discussion'}, True),
])
def test_direct_admission_uses_source_language_and_preserves_input(monkeypatch, language, text, reply, accepted):
    source = [{'start': 0.5, 'end': 5.0, 'text': text}]
    original = deepcopy(source)
    monkeypatch.setattr(e, '_summary_call', lambda *args, **kwargs: reply)
    if accepted:
        assert e.summarize_segments(source, language)['summary'] == reply['summary']
    else:
        with pytest.raises(e.EnhancementError, match='unexpected writing system'):
            e.summarize_segments(source, language)
    assert source == original
