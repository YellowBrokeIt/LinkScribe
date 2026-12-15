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


def split_reference(text):
    parts = text.split('. ')
    return [part + '.' for part in parts[:-1]] + parts[-1:]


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
            items = json.loads(user.split('JSON input: ', 1)[1])
            assert ' '.join(item['text'] for item in items) == paragraphs[0]
            return {'translations': split_reference(references[0])}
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
    assert calls[1]['response_schema']['properties']['translations']['minItems'] == 4
    assert calls[1]['response_schema']['properties']['translations']['maxItems'] == 4
    assert 'pattern' in calls[1]['response_schema']['properties']['translations']['items']
    assert 'εκτυπώσεις' not in calls[1]['messages'][0]['content']
    assert 'Silence-consent distinction' in calls[1]['messages'][0]['content']


@pytest.mark.parametrize('bad', [OBSERVED, ' '.join(OBSERVED.split()[:-5]),
                                 CASE['reference_translations'][0].split('\n\n')[0].replace('42', '43')])
def test_invalid_recovery_preserves_original(monkeypatch, bad):
    original = deepcopy(CASE['segments'])
    snapshot = deepcopy(original)
    calls, controls = install(monkeypatch, [[OBSERVED], split_reference(bad)])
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


# Actual second inference from artifact 16847801946: the repeated count was
# removed, but the model introduced printed copies and other semantic errors.
ACTUAL_RETRY = 'Στην αρχή της συνεδρίασης του κοινωνικού αρχείου, Μαρία έλεγε 17 ηχογραφήσεις. Μόνο 3 ομολογήσεις έχουν συμφωνήσει να δημοσιοποιηθούν; τα άλλα εκτυπώσεις ήταν ακόμα προσωπικά. Από τον χρώμα 42 σε ένα κίτρινο ετικέτα για να αναγνωρίσει το συρματάριο, όχι για να αριθμήσει τις συνεντευξεις. Το ομάδα συμφωνήθηκε ότι η σιωπή μιας ατομικής προσωπικότητας δεν πρέπει να αντιστοιχίζεται ως άδεια για δημοσίευση.'


def test_actual_retry_remains_rejected(monkeypatch):
    original = deepcopy(CASE['segments'])
    snapshot = deepcopy(original)
    calls, controls = install(monkeypatch, [[OBSERVED], split_reference(ACTUAL_RETRY)])
    with pytest.raises(ai.EnhancementError, match='media recording into a printed copy'):
        ai.translate_segments(original, 'el', 'en')
    assert original == snapshot and len(calls) == 2 and controls


def test_recovery_rejects_moved_counts_even_with_same_total(monkeypatch):
    original = deepcopy(CASE['segments'])
    snapshot = deepcopy(original)
    replies = split_reference(CASE['reference_translations'][0].split('\n\n')[0])
    replies[0] = replies[0].replace('17', '3')
    replies[1] = replies[1].replace('3', '17')
    calls, controls = install(monkeypatch, [[OBSERVED], replies])
    with pytest.raises(ai.EnhancementError, match='numeric value'):
        ai.translate_segments(original, 'el', 'en')
    assert original == snapshot and len(calls) == 2 and controls
