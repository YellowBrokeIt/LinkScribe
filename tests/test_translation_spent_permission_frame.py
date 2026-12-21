"""Actual cbb4da8 failure (artifact 17105022688); alternate replies synthetic."""
from copy import deepcopy
import hashlib
import json

import enhancements as ai
import pytest
from test_translation_surplus_number_recovery import CASE, OBSERVED
from test_translation_permission_slot import MARKER, SOURCE_CLAUSE, REFERENCE_CLAUSE, PROJECTED_CLAUSE

PARAGRAPHS = CASE['segments'][0]['text'].split('\n\n')
REFERENCES = CASE['reference_translations'][0].split('\n\n')
SOURCE = PARAGRAPHS[-2]
ACTUAL = 'Πριν κλείσει η συνεδρίαση, η Μαρία ανάγνωσε ξανά το πρόγραμμα. Το πρώτο συνεδρία ελέγχου ήταν προγραμματισμένο για 14 Ιουνίου, όχι 4 Ιουνίου. Δύο επιστρέφοντας θα συγκρίναν το αρχικό, το μέσο και το τέλος του κάθε μακρύς συνέντευξης, ώστε να δεν παραλείψει ένα παράγραφο τελικού. Αν η συνοπτική αναφορά είπε ότι η άδεια έχει δοθεί ότι έχει ζητηθεί, θα το διορθώναν πριν δείξουν το στην Σοφία.'


def test_actual_failed_reply_still_rejected():
    assert hashlib.sha256(ACTUAL.encode()).hexdigest() == 'ad43289ae11610819cb1fa58d6776d571a1452c32fc51cd689f23beb38bba2e8'
    with pytest.raises(ai.EnhancementError, match='requested and granted permission'):
        ai._translation_result([{'text': SOURCE}], [{'text': ACTUAL}], 'en', 'el')


@pytest.mark.parametrize('bad', [None, 'contrast', 'numbers'])
def test_one_spent_permission_frame(monkeypatch, bad):
    source = deepcopy(CASE['segments'])
    before = deepcopy(source)
    lookup = dict(zip(PARAGRAPHS, REFERENCES))
    for paragraph, reference in zip(PARAGRAPHS, REFERENCES):
        frame = ai._complete_declarative_parts(paragraph, 'en', allow_english_internal_punctuation=True)
        ref = ai._complete_declarative_parts(reference, 'el')
        if frame and ref and len(frame[0]) == len(ref[0]):
            lookup.update(zip(frame[0], ref[0]))
    calls = []
    for key in ('LINKSCRIBE_TRANSLATION_MODEL', 'LINKSCRIBE_TRANSLATION_BACKEND', 'LINKSCRIBE_OLLAMA_MODEL'):
        monkeypatch.delenv(key, raising=False)
    def respond(payload):
        calls.append(deepcopy(payload))
        items = json.loads(payload['messages'][1]['content'].split('JSON input: ', 1)[1])
        cores = [item['text'] for item in items]
        if len(calls) == 1:
            return {'translations': [OBSERVED]}
        if ' '.join(cores).replace(MARKER, SOURCE_CLAUSE) == SOURCE:
            assert len(cores) == 4
            assert 'είχε δοθεί ενώ είχε μόνο ζητηθεί' in payload['messages'][0]['content']
            assert len(ai._translation_json(cores).encode()) <= ai.MAX_JSON_TRANSLATION_INPUT_BYTES
            spec = payload['response_schema']['properties']['translations']
            assert spec['minItems'] == spec['maxItems'] == 4
            assert 'pattern' in spec['items']
            assert cores[-1].count(MARKER) == 1 and MARKER in payload['messages'][0]['content']
            answers = [lookup[core.replace(MARKER, SOURCE_CLAUSE)] for core in cores]
            answers[-1] = answers[-1].replace(REFERENCE_CLAUSE, MARKER)
            assert answers[-1].count(MARKER) == 1
            if bad == 'contrast':
                answers[-1] = ACTUAL.split('. ')[-1]
            if bad == 'numbers':
                answers[1] = answers[1].replace('14', '15')
            return {'translations': answers}
        return {'translations': [lookup[core] if '[[LSREF_A]]' not in core else
                                 lookup[core.replace('[[LSREF_A]]', 'LA-27')].replace('LA-27', '[[LSREF_A]]')
                                 for core in cores]}
    monkeypatch.setattr(ai, '_ollama', respond)
    if bad:
        with pytest.raises(ai.EnhancementError, match='requested and granted permission|numeric value'):
            ai.translate_segments(source, 'el', 'en')
        assert len(calls) == len(PARAGRAPHS)
    else:
        assert ai.translate_segments(source, 'el', 'en') == [{**source[0], 'text': CASE['reference_translations'][0].replace(REFERENCE_CLAUSE, PROJECTED_CLAUSE)}]
        assert len(calls) == len(PARAGRAPHS) + 1
    assert source == before


@pytest.mark.parametrize('text', [
    'There were 3 chairs. Permission was granted.',
    'Permission was granted when it was only requested for 3 people. They left.',
    'They left 3 files. Permission was granted when it was only requested. Consent was given when it was only requested.',
    'They left 3 files. "Permission was granted when it was only requested."',
    'They left LA-27. Permission was granted when it was only requested.',
])
def test_ambiguous_or_unrelated_numeric_prose_is_not_framed(text):
    assert ai._spent_plain_sentence_parts(text, 'en', 'el') is None


def test_exact_source_and_budget(monkeypatch):
    parts, separators = ai._spent_plain_sentence_parts(SOURCE, 'en', 'el')
    assert parts[0] + ''.join(sep + part for sep, part in zip(separators, parts[1:])) == SOURCE
    assert ai._spent_plain_sentence_parts(SOURCE, 'el', 'en') is None
    monkeypatch.setattr(ai, 'MAX_JSON_TRANSLATION_INPUT_BYTES', 100)
    assert ai._spent_plain_sentence_parts(SOURCE, 'en', 'el') is None
