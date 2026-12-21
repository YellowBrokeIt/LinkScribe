"""Exact native failed paragraph, with synthetic recovery controls."""
from copy import deepcopy
import json
import re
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


# Exact first and second responses from 1b1fff1 artifact 16894125422.
# This run did not duplicate 17, but the wrong red label triggered a whole
# paragraph retry that copied the source language and damaged its count.
ACTUAL_COLOR_ONLY = 'Στην αρχή της συνάντησης του κοινωνικού αρχείου, Μαρία έλεγε 17 ηχογραφήσεις. Μόνο 3 ομιλητές έχουν συμφωνήσει να δημοσιοποιηθούν; τα άλλα καταγραφήματα ήταν ακόμα προσωπικά. Εγράφει τον αριθμό 42 σε ένα κόκκινο ετικέτα για να ταυτοποιηθεί η συστοιχία, όχι για να αριθμήσει τις ηχογραφήσε: Η ομάδα συμφωνήθηκε ότι η σιωπή ενός άτομου δεν πρέπει να αντισταθεί ως άδεια για δημοσίευση.'
ACTUAL_COLOR_ECHO = "At the start of the community archive meeting, Maria counted 1: 17 recorded interviews. Only 3 speakers had agreed to public release; the other recordings were still private. She wrote the number 42 on a yellow label to identify the storage box, not to count the interviews. The group agreed that a person's silence must never be treated as permission to publish."


@pytest.mark.parametrize('first_reply', [OBSERVED, ACTUAL_COLOR_ONLY])
def test_native_surplus_number_recovers_one_paragraph(monkeypatch, first_reply):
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
            return {'translations': [first_reply]}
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
                from test_translation_permission_slot import MARKER, SOURCE_CLAUSE, REFERENCE_CLAUSE
                if MARKER in core:
                    assert core.count(MARKER) == 1 and MARKER in payload['messages'][0]['content']
                    result = lookup[core.replace(MARKER, SOURCE_CLAUSE)].replace(REFERENCE_CLAUSE, MARKER)
                    assert result.count(MARKER) == 1
                    results.append(result)
                else:
                    results.append(lookup[core])
        return {'translations': results}
    monkeypatch.setattr(ai, '_ollama', respond)
    from test_translation_permission_slot import REFERENCE_CLAUSE, PROJECTED_CLAUSE
    assert ai.translate_segments(original, 'el', 'en') == [{**original[0], 'text': CASE['reference_translations'][0].replace(REFERENCE_CLAUSE, PROJECTED_CLAUSE)}]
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


# Actual 6b6d8fc native retry, artifact 16867333529. The first entry also
# converted 17 to 1:17. The source-language copy must not satisfy the grammar.
ACTUAL_ENGLISH_RETRY = ['At the start of the community archive meeting, Maria counted 1:17 recorded interviews.', 'Only 3 speakers had agreed to public release; the other recordings were still private.', 'She wrote the number 42 on a yellow label to identify the storage box, not to count the interviews.', "The group agreed that a person's silence must never be treated as permission to publish."]

def test_native_english_echo_is_outside_recovery_grammar(monkeypatch):
    original = deepcopy(CASE['segments'])
    snapshot = deepcopy(original)
    calls, controls = install(monkeypatch, [[OBSERVED], ACTUAL_ENGLISH_RETRY])
    with pytest.raises(ai.EnhancementError, match='translation'):
        ai.translate_segments(original, 'el', 'en')
    assert original == snapshot and len(calls) == 2 and controls
    schema = calls[1]['format']['properties']['translations']
    assert schema['minItems'] == schema['maxItems'] == 4
    pattern = schema['items']['pattern']
    assert all(not re.fullmatch(pattern, item) for item in ACTUAL_ENGLISH_RETRY)
    assert all(re.fullmatch(pattern, item) for item in split_reference(
        CASE['reference_translations'][0].split('\n\n')[0]))
    assert 'όχι αντιγραφή του αγγλικού κειμένου' in calls[1]['messages'][0]['content']


@pytest.mark.parametrize('text,accepted', [
    ('Maria είπε 17.', True), ('Dr. Μαρία μίλησε.', True),
    ('42.5 ευρώ.', True), ('Η τιμή είναι 42.5.', True),
    ('Ένα.', True), ('Α.', True), ('Maria said 17.', False),
    ('Only 3 speakers.', False), ('42.5.', False),
    ('Μαρία...', False), ('Μαρία.. είπε.', False),
    ('Μαρία… είπε.', False), ('Μαρία είπε .', False),
    ('Μαρία είπε', False), ('Μαρία\nείπε.', False),
])
def test_recovery_grammar_keeps_valid_mixed_script_and_complete_endings(monkeypatch, text, accepted):
    calls, _ = install(monkeypatch, [[OBSERVED], ACTUAL_ENGLISH_RETRY])
    with pytest.raises(ai.EnhancementError):
        ai.translate_segments(deepcopy(CASE['segments']), 'el', 'en')
    pattern = calls[1]['format']['properties']['translations']['items']['pattern']
    assert bool(re.fullmatch(pattern, text)) is accepted


def test_actual_recovery_deadline_uses_bounded_request(monkeypatch):
    """Replay the captured first response and deadline; new cap failure is synthetic."""
    import hashlib
    original = deepcopy(CASE['segments'])
    snapshot = deepcopy(original)
    observed_requests = []
    controls = []
    def fingerprint(payload):
        return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True,
                                         separators=(',', ':')).encode()).hexdigest()
    def replay(path, payload, timeout):
        assert path == '/api/chat'
        if ai.is_ollama_control_request(payload):
            controls.append(payload)
            assert timeout == 5
            assert fingerprint(payload) == '93b899afaf36da56e92d7cd0da155724b0a3c259fc68d477e90a9f197006edce'
            return {'done': True, 'done_reason': 'unload'}
        assert timeout == 240
        observed_requests.append(deepcopy(payload))
        digest = fingerprint(payload)
        if len(observed_requests) == 1:
            # Preserve the exact historical fingerprint after removing only
            # the explicitly added consent-relation guidance. This is a replay
            # of the old response, not fresh inference with the changed prompt.
            prior = deepcopy(payload)
            hint = 'In this relation, treated as means θεωρείται or εκλαμβάνεται, not αντισταθεί (resist). '
            assert prior['messages'][0]['content'].count(hint) == 1
            prior['messages'][0]['content'] = prior['messages'][0]['content'].replace(hint, '')
            count_hint = ai._INITIAL_COUNTED_OBJECT_GUIDANCE
            assert prior['messages'][0]['content'].count(count_hint) == 1
            prior['messages'][0]['content'] = prior['messages'][0]['content'].replace(count_hint, '')
            assert fingerprint(prior) == 'a8694fff88203505eef284aefe96642d6fdf98d66d839eff169b0b5b8c5170b2'
            return {'done': True, 'done_reason': 'stop', 'message': {
                'role': 'assistant', 'content': json.dumps({'translations': [OBSERVED]})}}
        assert len(observed_requests) == 2
        if digest == '279b04ec72846b1b235b071f225773254d282b1a55298c96e7fdb0f4cbdabe7a':
            raise TimeoutError('Local Ollama request deadline expired.')
        # The model can still fail: never store a response that hit its cap.
        assert 768 <= payload['options']['num_predict'] < 1245
        assert payload['format']['properties']['translations']['items']['maxLength'] == 329
        assert 'Do not combine paragraphs' not in payload['messages'][0]['content']
        return {'done': True, 'done_reason': 'length', 'message': {'content': '{}'}}
    monkeypatch.setattr(ai, 'local_ollama_json', replay)
    with pytest.raises(ai.EnhancementError, match='response limit'):
        ai.translate_segments(original, 'el', 'en')
    assert original == snapshot and len(observed_requests) == 2 and controls


def test_recovery_rejects_oversized_sentence_even_if_backend_ignores_schema(monkeypatch):
    original = deepcopy(CASE['segments'])
    snapshot = deepcopy(original)
    replies = split_reference(CASE['reference_translations'][0].split('\n\n')[0])
    replies[0] = replies[0][:-1] + ' ' + ' '.join(['επιπλέον'] * 100) + '.'
    calls, controls = install(monkeypatch, [[OBSERVED], replies])
    respond = ai.local_ollama_json
    def no_later_request(path, payload, timeout):
        if not ai.is_ollama_control_request(payload):
            assert len(calls) < 2, 'oversized recovery must not proceed to the next paragraph'
        return respond(path, payload, timeout)
    monkeypatch.setattr(ai, 'local_ollama_json', no_later_request)
    with pytest.raises(ai.EnhancementError, match='did not return complete sentences'):
        ai.translate_segments(original, 'el', 'en')
    assert original == snapshot and len(calls) == 2 and controls


def test_recovery_pattern_preserves_previous_language_on_short_inputs(monkeypatch):
    from itertools import product
    calls, _ = install(monkeypatch, [[OBSERVED], ACTUAL_ENGLISH_RETRY])
    with pytest.raises(ai.EnhancementError):
        ai.translate_segments(deepcopy(CASE['segments']), 'el', 'en')
    pattern = re.compile(calls[1]['format']['properties']['translations']['items']['pattern'])
    prior = re.compile(
        r'^(?:[^.\r\n…]+[.])*[^.\r\n…]*[Α-Ωα-ωΆΈΉΊΌΎΏάέήίόύώϊϋΐΰΪΫ]'
        r'(?:[^.\r\n…]*[.](?:[^.\r\n…]+[.])*[^.\r\n…]*[^. \t\r\n…]'
        r'|[^.\r\n…]*[^. \t\r\n…])?[.]$')
    for length in range(6):
        for chars in product('Aα.1 \t\n…', repeat=length):
            text = ''.join(chars)
            assert bool(pattern.fullmatch(text)) == bool(prior.fullmatch(text)), repr(text)


@pytest.mark.parametrize('defect', ['actual_echo', 'missing_color', 'wrong_color', 'moved_number', 'moved_color'])
def test_dense_color_retry_does_not_save_unbound_replies(monkeypatch, defect):
    original = deepcopy(CASE['segments'])
    snapshot = deepcopy(original)
    replies = split_reference(CASE['reference_translations'][0].split('\n\n')[0])
    if defect == 'actual_echo':
        replies = [ACTUAL_COLOR_ECHO]
    elif defect == 'missing_color':
        replies[2] = replies[2].replace('κίτρινη ', '')
    elif defect == 'wrong_color':
        replies[2] = replies[2].replace('κίτρινη', 'κόκκινη')
    elif defect == 'moved_color':
        replies[2] = replies[2].replace('κίτρινη ', '')
        replies[3] = replies[3][:-1] + ', με κίτρινη ετικέτα.'
    else:
        replies[0] = replies[0].replace('17', '3')
        replies[1] = replies[1].replace('3', '17')
    calls, controls = install(monkeypatch, [[ACTUAL_COLOR_ONLY], replies])
    with pytest.raises(ai.EnhancementError, match='translation'):
        ai.translate_segments(original, 'el', 'en')
    assert original == snapshot and len(calls) == 2 and controls
    schema = calls[1]['format']['properties']['translations']
    assert schema['minItems'] == schema['maxItems'] == 4
    assert 'pattern' in schema['items']
    assert calls[1]['options']['num_predict'] == 848
