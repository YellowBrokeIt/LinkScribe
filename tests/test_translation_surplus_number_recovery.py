"""Exact native failed paragraph, with synthetic recovery controls."""
from copy import deepcopy
import json
from pathlib import Path

import enhancements as ai
import pytest
from test_translation_clipped_satoshi_unit import settings, install

CASE = next(case for case in json.loads(
    (Path(__file__).parent / 'fixtures/translation_quality_cases.json').read_text(encoding='utf-8'))['cases']
    if case['id'] == 'long-en-el-community-archive')
OBSERVED = 'Στην αρχή της συνάντησης του κοινωνικού αρχείου, Μαρία έλεγε 17 ηχογραφήσεις. Μόνο 3 ομιλητές έχουν συμφωνήσει να δημοσιοποιηθούν; τα άλλα καταγραφήματα ήταν ακόμα προσωπικά. Εγράφει τον αριθμό 42 σε ένα κόκκινο ετικέτα για να ταυτοποιηθεί η συστατική κάτω, όχι για να απαριθμήσει τις ηχογραφήσε 17. Το ομάδα συμφωνήθηκε ότι η σιωπή μιας προσωπικής ομάδας δεν πρέπει να αντιστοιχίζεται σε άδεια να δημοσιοποιηθεί.'


def test_native_surplus_number_recovers_one_paragraph(monkeypatch):
    original = deepcopy(CASE['segments'])
    snapshot = deepcopy(original)
    paragraphs = original[0]['text'].split('\n\n')
    references = CASE['reference_translations'][0].split('\n\n')
    # The first response is actual native output; all later responses are
    # synthetic references. Later requests may have protected references.
    lookup = dict(zip(paragraphs, references))
    for paragraph, reference in zip(paragraphs, references):
        frame = (ai._spent_interview_sentence_parts(paragraph, 'en', 'el')
                 or ai._spent_plain_sentence_parts(paragraph, 'en', 'el'))
        if frame:
            reference_frame = ai._complete_declarative_parts(reference, 'el')
            assert reference_frame is not None and len(reference_frame[0]) == len(frame[0])
            lookup.update(zip(frame[0], reference_frame[0]))
    calls = []
    def respond(payload):
        calls.append(deepcopy(payload))
        user = payload['messages'][1]['content']
        if len(calls) == 1:
            assert json.loads(user.split('JSON input: ', 1)[1])[0]['text'] == paragraphs[0]
            return {'translations': [OBSERVED]}
        if len(calls) == 2:
            assert user == paragraphs[0]
            return {'translations': [references[0]]}
        items = json.loads(user.split('JSON input: ', 1)[1])
        results = []
        for item in items:
            core = item['text']
            if '[[LSREF_A]]' in core:
                core = core.replace('[[LSREF_A]]', 'LA-27')
                results.append(references[paragraphs.index(core)].replace('LA-27', '[[LSREF_A]]'))
            else:
                results.append(lookup[core])
        return {'translations': results}
    monkeypatch.setattr(ai, '_ollama', respond)
    assert ai.translate_segments(original, 'el', 'en') == [{**original[0], 'text': CASE['reference_translations'][0]}]
    assert original == snapshot and len(calls) == len(paragraphs) + 1
    assert calls[1]['response_schema'] == calls[0]['response_schema']


@pytest.mark.parametrize('bad', [OBSERVED, ' '.join(OBSERVED.split()[:-5]),
                                 CASE['reference_translations'][0].split('\n\n')[0].replace('42', '43')])
def test_invalid_recovery_preserves_original(monkeypatch, bad):
    original = deepcopy(CASE['segments'])
    snapshot = deepcopy(original)
    calls, controls = install(monkeypatch, [[OBSERVED], [bad]])
    with pytest.raises(ai.EnhancementError, match='numeric value|translation'):
        ai.translate_segments(original, 'el', 'en')
    assert original == snapshot and len(calls) == 2 and controls


@pytest.mark.parametrize('before,after,source,target,expected', [
    ('There are 17 and 3.', 'Υπάρχουν 17 και 3 και 17.', 'en', 'el', True),
    ('There are 17 and 3.', 'Υπάρχουν 17 και 4 και 17.', 'en', 'el', False),
    ('There are 17 and 3.', 'Υπάρχουν 17 και 3 και 99.', 'en', 'el', False),
    ('There are 17 and 3.', 'Υπάρχουν 17 και 3 και 17 και 17.', 'en', 'el', False),
    ('There are 17 and 17.', 'Υπάρχουν 17 και 17 και 17.', 'en', 'el', False),
    ('There are -17 and 3.', 'Υπάρχουν -17 και 3 και -17.', 'en', 'el', False),
    ('Υπάρχουν 17 και 3.', 'There are 17 and 3 and 17.', 'el', 'en', True),
    ('There are 17 and 3.', 'There are 17 and 3 and 17.', None, 'el', False),
])
def test_surplus_admission_is_strict(before, after, source, target, expected):
    assert ai._single_surplus_translation_number(before, after, source, target) is expected
