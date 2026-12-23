"""Actual 365cdc4 inference prefix; alternate framed replies are synthetic."""
from copy import deepcopy
import json
import hashlib
from pathlib import Path
import re

import enhancements as ai
import pytest
from test_translation_surplus_number_recovery import CASE

OBSERVED = json.loads((Path(__file__).parent / 'fixtures/permission_retry_365cdc4.json').read_text(encoding='utf-8'))['observed']
PARAGRAPHS = CASE['segments'][0]['text'].split('\n\n')
REFERENCES = CASE['reference_translations'][0].split('\n\n')


@pytest.mark.parametrize('bad', [None, 'actual_echo', 'contrast', 'numbers', 'copy', 'count', 'counted_prefix'])
def test_permission_sentence_retry_after_actual_prefix(monkeypatch, bad):
    original = deepcopy(CASE['segments'])
    before = deepcopy(original)
    calls = []
    for key in ('LINKSCRIBE_TRANSLATION_MODEL', 'LINKSCRIBE_TRANSLATION_BACKEND', 'LINKSCRIBE_OLLAMA_MODEL'):
        monkeypatch.delenv(key, raising=False)

    def respond(payload):
        calls.append(deepcopy(payload))
        i = len(calls) - 1
        if bad == 'counted_prefix' and i == 1:
            entries = json.loads(payload['messages'][1]['content'].split('JSON input: ', 1)[1])
            assert ' '.join(entry['text'] for entry in entries) == PARAGRAPHS[0]
            parts, _ = ai._complete_declarative_parts(REFERENCES[0], 'el')
            parts[0] = parts[0].replace('μέτρησε', 'έλεγε')
            return {'translations': parts}
        if i < 7:
            request = {'messages': deepcopy(payload['messages']), 'schema': payload['response_schema']}
            # Keep the original fingerprint, subtracting only the new source-local hint.
            hint = ("A monetary charge is χρέωση (an amount charged for a payment or service). "
                    "Preserve the charge, its amount and any explicit denial of that charge. ")
            if i == 2:
                assert request['messages'][0]['content'].count(hint) == 1
                request['messages'][0]['content'] = request['messages'][0]['content'].replace(hint, '', 1)
            else:
                assert hint not in request['messages'][0]['content']
            digest = hashlib.sha256(json.dumps(request, ensure_ascii=False, sort_keys=True,
                                               separators=(',', ':')).encode()).hexdigest()
            assert digest == OBSERVED[i]['request_sha256']
            # Preserve the captured request fingerprint and all raw evidence.
            # Substitute a reference prefix only to isolate the later retry.
            if i in (0, 2) and bad != 'counted_prefix':
                return {'translations': [REFERENCES[i]]}
            return deepcopy(OBSERVED[i]['reply'])
        items = json.loads(payload['messages'][1]['content'].split('JSON input: ', 1)[1])
        cores = [item['text'] for item in items]
        if i == 7:
            assert ' '.join(cores) == PARAGRAPHS[-2] and len(cores) == 4
            assert 'είχε δοθεί ενώ είχε μόνο ζητηθεί' in payload['messages'][0]['content']
            spec = payload['response_schema']['properties']['translations']
            assert spec['minItems'] == spec['maxItems'] == 4
            assert len(ai._translation_json(cores).encode()) <= ai.MAX_JSON_TRANSLATION_INPUT_BYTES
            replies, _ = ai._complete_declarative_parts(REFERENCES[-2], 'el')
            assert len(replies) == 4
            assert all(re.fullmatch(spec['items']['pattern'], reply) for reply in replies)
            if bad == 'actual_echo':
                return deepcopy(OBSERVED[7]['reply'])
            if bad == 'contrast':
                replies[-1] = 'Η άδεια είχε δοθεί ότι είχε ζητηθεί.'
            if bad == 'numbers':
                replies[1] = replies[1].replace('14', '15')
            if bad == 'copy':
                replies[0] = cores[0]
            if bad == 'count':
                replies.pop()
            return {'translations': replies}
        assert i == 8 and len(cores) == 1
        assert cores[0].replace('[[LSREF_A]]', 'LA-27') == PARAGRAPHS[-1]
        reply = REFERENCES[-1]
        if '[[LSREF_A]]' in cores[0]:
            reply = reply.replace('LA-27', '[[LSREF_A]]')
        return {'translations': [reply]}

    monkeypatch.setattr(ai, '_ollama', respond)
    if bad == 'counted_prefix':
        with pytest.raises(ai.EnhancementError, match='counting objects into a speech act'):
            ai.translate_segments(original, 'el', 'en')
        assert len(calls) == 2
    elif bad:
        with pytest.raises(ai.EnhancementError, match='translation|numeric value'):
            ai.translate_segments(original, 'el', 'en')
        assert len(calls) == 8
    else:
        result = ai.translate_segments(original, 'el', 'en')
        assert len(calls) == 9
        expected = REFERENCES[:1] + [REFERENCES[i] if i == 2 else OBSERVED[i]['reply']['translations'][0] for i in range(1, 6)] + REFERENCES[-2:]
        # Captured raw replies are unchanged; final projection corrects only the repeated name.
        assert result == [{**original[0], 'text': '\n\n'.join(expected).replace('Ελένι', 'Ελένη')}]
    assert original == before
