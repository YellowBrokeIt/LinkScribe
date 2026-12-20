"""6d05a99 native late permission recovery (artifact 17356841782)."""
from copy import deepcopy
import hashlib
import json
import re

import enhancements as ai
import pytest
from test_translation_spent_permission_frame import ACTUAL, CASE, PARAGRAPHS, REFERENCES, SOURCE
from test_translation_clipped_satoshi_unit import settings

HINT = ('Κάθε στοιχείο μόνο η ελληνική μετάφραση, χωρίς το αγγλικό πρωτότυπο, '
        'id, text ή βέλη αντιστοίχισης. ')
# Actual first echoed native entry, not a synthesized failure.
ECHO = ('Before closing the meeting, Maria read the schedule again. '
        '(id: 0, text: Before closing the meeting, Maria read the schedule again.) '
        '-> Πριν κλείσει η συνάντηση, η Μαρία αναγνήθηκε ξανά το ημερολόγιο.')
PARENT_SHA = 'a9dfc3a02d6d24d5eb68215d0bc0412ea7ad409bf62aff4af16f7c4c39f8c0d5'


def digest(payload):
    return hashlib.sha256(json.dumps(payload, ensure_ascii=True, sort_keys=True,
                                     separators=(',', ':')).encode()).hexdigest()


@pytest.mark.parametrize('bad', [False, True])
def test_dense_permission_recovery_blocks_native_input_echo(monkeypatch, bad):
    source = deepcopy(CASE['segments'])
    snapshot = deepcopy(source)
    lookup = dict(zip(PARAGRAPHS, REFERENCES))
    calls = []
    controls = []
    def respond(path, payload, timeout):
        assert path == '/api/chat'
        if ai.is_ollama_control_request(payload):
            controls.append(payload)
            return {'done': True, 'done_reason': 'unload'}
        calls.append(deepcopy(payload))
        cores = [item['text'] for item in json.loads(
            payload['messages'][1]['content'].split('JSON input: ', 1)[1])]
        if cores == [SOURCE]:
            answers = [ACTUAL]
        elif ' '.join(cores) == SOURCE:
            assert len(cores) == 4 and payload['options']['num_predict'] == 904
            assert HINT in payload['messages'][0]['content']
            pattern = payload['format']['properties']['translations']['items']['pattern']
            assert not re.fullmatch(pattern, ECHO)
            parent = deepcopy(payload)
            parent['messages'][0]['content'] = parent['messages'][0]['content'].replace(HINT, '')
            previous = pattern.replace("[0-9 ,.'’«(–—-]*",
                r'(?:[^"\\Α-Ωα-ωΆΈΉΊΌΎΏάέήίόύώϊϋΐΰΪΫ.\r\n…][.]?)*', 1)
            parent['format']['properties']['translations']['items']['pattern'] = previous
            assert digest(parent) == PARENT_SHA
            assert re.fullmatch(previous, ECHO)
            assert not re.fullmatch(pattern, 'English prose Ελληνικά.')
            assert re.fullmatch(pattern, '2 εθελοντές θα βοηθούσαν.')
            assert re.fullmatch(pattern, 'Η τιμή είναι 42.5 ευρώ.')
            answers = ai._complete_declarative_parts(lookup[SOURCE], 'el')[0]
            assert all(re.fullmatch(pattern, value) for value in answers)
            if bad:
                answers[0] = ECHO
        else:
            answers = [lookup[core.replace('[[LSREF_A]]', 'LA-27')].replace('LA-27', '[[LSREF_A]]')
                       if '[[LSREF_A]]' in core else lookup[core] for core in cores]
        return {'done': True, 'done_reason': 'stop', 'message': {
            'role': 'assistant', 'content': json.dumps({'translations': answers})}}
    monkeypatch.setattr(ai, 'local_ollama_json', respond)
    if bad:
        with pytest.raises(ai.EnhancementError, match='complete sentences'):
            ai.translate_segments(source, 'el', 'en')
    else:
        assert ai.translate_segments(source, 'el', 'en') == [
            {**source[0], 'text': CASE['reference_translations'][0]}]
    assert source == snapshot and controls
    assert len(calls) == len(PARAGRAPHS) + (0 if bad else 1)
