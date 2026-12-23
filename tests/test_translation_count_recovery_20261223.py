"""Exact first response from artifact 17684273692; later replies are synthetic."""
from copy import deepcopy
import hashlib
import json

import enhancements as ai
import pytest
from test_translation_surplus_number_recovery import CASE, split_reference

OBSERVED = 'Στην αρχή της συνάντησης του κοινωνικού αρχείου, Μαρία έλεγε 17 ηχογραφήσεις. Μόνο 3 ομιλητές έχουν συμφωνήσει να δημοσιοποιηθούν; τα άλλα καταγραφές ήταν ακόμα προσωπικά. Εγράφει τον αριθμό 42 σε ένα κίτρινο ετικέτα για να αναγνωρίσει το συρματοφορτού, όχι για να απαριθμήσει τις ηχογραφήσεας. Το ομάδα συμφωνήθηκε ότι η σιωπή ενός άτομου δεν πρέπει να θεωρείται ως άδεια να δημοσιοποιηθεί.'
PARAGRAPHS = CASE['segments'][0]['text'].split('\n\n')
REFERENCES = CASE['reference_translations'][0].split('\n\n')


@pytest.mark.parametrize('bad', [None, 'count', 'number', 'missing', 'copy', 'container'])
def test_first_actual_count_failure_uses_existing_bounded_recovery(monkeypatch, bad):
    source = deepcopy(CASE['segments'])
    before = deepcopy(source)
    calls = []
    lookup = dict(zip(PARAGRAPHS, REFERENCES))
    for paragraph, reference in zip(PARAGRAPHS, REFERENCES):
        frame = (ai._spent_interview_sentence_parts(paragraph, 'en', 'el')
                 or ai._spent_plain_sentence_parts(paragraph, 'en', 'el'))
        if frame:
            translated = ai._complete_declarative_parts(reference, 'el')
            assert translated and len(frame[0]) == len(translated[0])
            lookup.update(zip(frame[0], translated[0]))
    for key in ('LINKSCRIBE_TRANSLATION_MODEL', 'LINKSCRIBE_TRANSLATION_BACKEND', 'LINKSCRIBE_OLLAMA_MODEL'):
        monkeypatch.delenv(key, raising=False)

    def reply(payload):
        calls.append(deepcopy(payload))
        entries = json.loads(payload['messages'][1]['content'].split('JSON input: ', 1)[1])
        texts = [entry['text'] for entry in entries]
        if len(calls) == 1:
            assert texts == PARAGRAPHS[:1]
            binding = {'messages': payload['messages'], 'schema': payload['response_schema']}
            assert hashlib.sha256(json.dumps(binding, ensure_ascii=False, sort_keys=True,
                    separators=(',', ':')).encode()).hexdigest() == '5418129b948b59fcf37f4204c3eb7d7f901b27b01593ba361c2bf511a055f8b3'
            return {'translations': [OBSERVED]}
        if len(calls) == 2:
            assert ' '.join(texts) == PARAGRAPHS[0] and len(texts) == 4
            assert 'Counting objects' in payload['messages'][0]['content']
            spec = payload['response_schema']['properties']['translations']
            assert spec['minItems'] == spec['maxItems'] == 4
            assert payload['num_predict'] <= 2048
            assert len(ai._translation_json(texts).encode()) <= ai.MAX_JSON_TRANSLATION_INPUT_BYTES
            parts = split_reference(REFERENCES[0])
            if bad == 'count': parts[0] = parts[0].replace('μέτρησε', 'έλεγε')
            if bad == 'number': parts[0] = parts[0].replace('17', '18')
            if bad == 'missing': parts.pop()
            if bad == 'copy': parts[0] = texts[0]
            if bad == 'container': parts[2] = parts[2].replace('κουτί αποθήκευσης', 'συστοιχία')
            return {'translations': parts}
        assert bad is None, 'No later requests after a failed recovery'
        return {'translations': [lookup[text.replace('[[LSREF_A]]', 'LA-27')].replace('LA-27', '[[LSREF_A]]')
                                 if '[[LSREF_A]]' in text else lookup[text] for text in texts]}

    monkeypatch.setattr(ai, '_ollama', reply)
    if bad:
        with pytest.raises(ai.EnhancementError):
            ai.translate_segments(source, 'el', 'en')
        assert len(calls) == 2
    else:
        assert ai.translate_segments(source, 'el', 'en') == [{**before[0], 'text': CASE['reference_translations'][0]}]
        assert len(calls) == len(PARAGRAPHS) + 1
    assert source == before
