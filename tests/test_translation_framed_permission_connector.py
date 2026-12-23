"""Exact 079a4cb framed response; reference prefix/suffix controls are synthetic."""
from copy import deepcopy
import hashlib
import json

import enhancements as ai
import pytest
from test_translation_spent_permission_frame import CASE, OBSERVED, PARAGRAPHS, REFERENCES, SOURCE

ACTUAL = [
    'Πριν κλείσει η συνεδρίαση, η Μαρία ανάγνετο το πρόγραμμα ξανά.',
    'Το πρώτο συνεδρία ελέγχου ήταν προγραμματισμένο για την 14 Ιουνίου, όχι για την 4 Ιουνίου.',
    'Δύο εθελοντές θα συγκρίναν το αρχικό, το μέσο και το τέλος της κάθε μακρύς συνέντευξη για να δεν παραλείψει ένα παράγραφο τελικού στο τέλος.',
    'Αν η συνοπτική αναφορά είπε ότι η άδεια έχει δοθεί ότι έχει μόνο ζητηθεί, θα το διορθώναν πριν δείξουν το στην Σοφία.',
]
CLAUSE = SOURCE.split('. ')[-1]
REPAIRED = ACTUAL[-1].replace('δοθεί ότι', 'δοθεί ενώ')


def test_exact_raw_reply_remains_rejected():
    assert hashlib.sha256(json.dumps(ACTUAL, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest() == (
        'c433c3da11cc839c4917097ef40d7d98fcee185ae2f662e96016a33c45e80641')
    with pytest.raises(ai.EnhancementError, match='requested and granted permission'):
        ai._translation_result([{'text': CLAUSE}], [{'text': ACTUAL[-1]}], 'en', 'el')


def test_only_the_second_connector_is_restored():
    assert ai._restore_framed_permission_connector(CLAUSE, ACTUAL[-1], 'en', 'el') == REPAIRED
    assert ai._restore_framed_permission_connector(CLAUSE, REPAIRED, 'en', 'el') == REPAIRED
    ai._translation_result([{'text': CLAUSE}], [{'text': REPAIRED}], 'en', 'el')


@pytest.mark.parametrize('before,after,source,target', [
    ('The permission had been granted.', ACTUAL[-1], 'en', 'el'),
    (CLAUSE + ' They also asked for permission.', ACTUAL[-1], 'en', 'el'),
    (CLAUSE, ACTUAL[-1].replace('μόνο ', ''), 'en', 'el'),
    (CLAUSE, ACTUAL[-1].replace('ζητηθεί', 'απορριφθεί'), 'en', 'el'),
    (CLAUSE, ACTUAL[-1] + ' Η άδεια εκκρεμούσε.', 'en', 'el'),
    (CLAUSE, ACTUAL[-1].replace('δοθεί ότι', 'δοθεί και'), 'en', 'el'),
    (CLAUSE, '«' + ACTUAL[-1] + '»', 'en', 'el'),
    (CLAUSE, ACTUAL[-1], 'el', 'en'),
    (CLAUSE.replace('permission', 'approval'), ACTUAL[-1], 'en', 'el'),
])
def test_ambiguous_or_unbound_reply_not_rewritten(before, after, source, target):
    assert ai._restore_framed_permission_connector(before, after, source, target) == after


@pytest.mark.parametrize('bad', [None, 'date', 'missing', 'copy'])
def test_spent_retry_frame_actual_reply(monkeypatch, bad):
    source = deepcopy(CASE['segments'])
    before = deepcopy(source)
    raw_replies = []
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
        cores = [item['text'] for item in json.loads(payload['messages'][1]['content'].split('JSON input: ', 1)[1])]
        if len(calls) == 1:
            return {'translations': [OBSERVED]}
        if ' '.join(cores) == SOURCE:
            assert len(cores) == 4
            assert 'είχε δοθεί ενώ είχε μόνο ζητηθεί' in payload['messages'][0]['content']
            answers = deepcopy(ACTUAL)
            if bad == 'date':
                answers[1] = answers[1].replace('14', '15')
            elif bad == 'missing':
                answers[-1] = answers[-1].replace('μόνο ', '')
            elif bad == 'copy':
                answers[-1] = cores[-1]
            raw_replies.append((answers, deepcopy(answers)))
            return {'translations': answers}
        return {'translations': [lookup[core] if '[[LSREF_A]]' not in core else
                                 lookup[core.replace('[[LSREF_A]]', 'LA-27')].replace('LA-27', '[[LSREF_A]]')
                                 for core in cores]}

    monkeypatch.setattr(ai, '_ollama', respond)
    if bad:
        with pytest.raises(ai.EnhancementError):
            ai.translate_segments(source, 'el', 'en')
        assert len(calls) == len(PARAGRAPHS)
    else:
        expected = REFERENCES[:-2] + [' '.join(ACTUAL[:-1] + [REPAIRED]), REFERENCES[-1]]
        assert ai.translate_segments(source, 'el', 'en') == [{**source[0], 'text': '\n\n'.join(expected)}]
        assert len(calls) == len(PARAGRAPHS) + 1
    assert source == before and len(raw_replies) == 1
    assert raw_replies[0][0] == raw_replies[0][1]
