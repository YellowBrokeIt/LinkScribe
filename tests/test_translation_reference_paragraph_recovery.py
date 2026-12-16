"""Combined omission/reference recovery from retained ec882b5 QA.

Actual retained first reply has a literal truncation marker; the full raw
first response is not available beyond that capture. The retry reply is
retained in full. Reference-corpus responses below are synthetic controls,
not new model output or language-quality evidence.
"""
from copy import deepcopy
import json
from pathlib import Path

import pytest
import enhancements as ai
from test_translation_reference_recovery import install, segments


CASE = next(case for case in json.loads(
    (Path(__file__).parent / 'fixtures/translation_quality_cases.json').read_text(encoding='utf-8'))['cases']
    if case['id'] == 'long-en-el-community-archive')
SOURCE = CASE['segments'][0]['text'].split('\n\n', 6)[-1]
REFERENCE = CASE['reference_translations'][0].split('\n\n', 6)[-1]
OMITTED = 'Πριν κλείσει η συνέντευξη, η Μαρία ανάγνωσε ξανά το πρόγραμμα. Η πρώτη ανάλυση ήταν προγραμματισμένη για 14 Ιουνίου, όχι 4 Ιουνίου. Δύο εθελοντές θα συγκρίναν το αρχικό, το μέσο και το τέλος της κάθε μεγάλης συνέντευξης, ώστε να δεν παραλείψει ένα τελικό παράγραφο. Αν το σύνοψις είπε ότι η άδεια έχθηκε όταν ήτα... (truncated)'
BAD_RETRY = 'Πριν κλείσει η συνέντευξη, η Μαρία ανάγνωσε ξανά το πρόγραμμα. Η πρώτη ανάλυση ήταν προγραμματισμένη για το 14 Ιουνίου, όχι για το 4 Ιουνίου. Δύο εθελοντές θα συγκρίναν το αρχικό, το μέσο και το τέλος της κάθε μεγάλης συνέντευξης, ώστε να δεν παραλείψει ένα παράγραφο τελικού. Αν το συμπλήρωμα είπε ότι η άδεια έχει επιτραπεί όταν ήτα: θα το διορθώναν πριν παρουσιαστεί στην Σοφία.\n\nΗ τελική απόφαση αφορούσε το φάκελο [[LSREF_A]]. Θα παραμείνει προσωπικό μέχρι να επιτραπεί η αποκλειστική του εκδόσεως από την Σοφία. Αν δεν απαντήσει, ο ομαδικός θα αποφασίσει να αναβαίνει την εκδόσεως αντί να ερμηνεύσει την ημιτονική ως συμφωνία. Η τελευταία συνέντευξη θα ξεκινήσει στις 16:30, και η Μαρία θα φέρει το κόκκινο κουτί. Η συνέντευξη έληξε χωρίς επιτρέποντας την εκδόσεως περισσότερων συνεντεύξεων.'
GOOD = REFERENCE.replace('LA-27', '[[LSREF_A]]').split('\n\n')


def test_omission_and_reference_share_one_bounded_paragraph_retry(monkeypatch):
    source = segments([SOURCE])
    original = deepcopy(source)
    calls = install(monkeypatch, [[OMITTED], GOOD])
    assert ai.translate_segments(source, 'el', 'en') == segments([REFERENCE])
    assert source == original and len(calls) == 2
    retry = calls[1]
    assert retry['messages'][1]['content'] == SOURCE.replace('LA-27', '[[LSREF_A]]')
    assert 'yellow box = κίτρινο κουτί' in retry['messages'][0]['content']
    assert 'ακριβώς 2 παραγράφους' in retry['messages'][0]['content']
    assert retry['response_schema']['properties']['translations']['minItems'] == 2
    assert retry['response_schema']['properties']['translations']['maxItems'] == 2
    protected = retry['messages'][1]['content'].split('\n\n')
    assert len(ai._translation_json(protected).encode()) <= ai.MAX_JSON_TRANSLATION_INPUT_BYTES


@pytest.mark.parametrize('reply, message', [
    ([BAD_RETRY], 'expected number'),
    (BAD_RETRY.split('\n\n'), 'requested and granted permission'),
    ([GOOD[0], BAD_RETRY.split('\n\n')[1]], 'object color'),
    ([GOOD[0] + ' [[LSREF_A]]', GOOD[1].replace('[[LSREF_A]]', '')], 'protected reference markers'),
    ([GOOD[0], GOOD[1].replace('16:30', '16:40')], 'numeric value'),
    ([GOOD[0], GOOD[1].replace('[[LSREF_A]]', 'LA-27')], 'protected reference markers'),
    ([SOURCE.split('\n\n')[0], GOOD[1]], 'unchanged'),
])
def test_combined_retry_fails_closed(monkeypatch, reply, message):
    calls = install(monkeypatch, [[OMITTED], reply])
    with pytest.raises(ai.EnhancementError, match=message):
        ai.translate_segments(segments([SOURCE]), 'el', 'en')
    assert len(calls) == 2


def test_reverse_direction_keeps_crlf_and_multiple_reference_occurrences(monkeypatch):
    source = 'Η αίθουσα ήταν έτοιμη.\r\n \r\nΟ φάκελος B-19 και ο φάκελος B-19 έμειναν ιδιωτικοί.'
    first = 'The room was ready.'
    second = 'Folder [[LSREF_A]] and folder [[LSREF_B]] remained private.'
    calls = install(monkeypatch, [[first], [first, second]])
    assert ai.translate_segments(segments([source]), 'en', 'el') == segments([
        first + '\r\n \r\n' + second.replace('[[LSREF_A]]', 'B-19').replace('[[LSREF_B]]', 'B-19')])
    assert calls[-1]['messages'][1]['content'] == source.replace('B-19', '[[LSREF_A]]', 1).replace('B-19', '[[LSREF_B]]', 1)
    assert len(calls) == 2


def test_reference_only_retry_also_anchors_color_without_changing_schema(monkeypatch):
    source = 'Keep folder LA-27 private and bring the yellow box.'
    first = 'Κρατήστε τον φάκελο LA-28 ιδιωτικό και φέρτε το κίτρινο κουτί.'
    correct = 'Κρατήστε τον φάκελο [[LSREF_A]] ιδιωτικό και φέρτε το κίτρινο κουτί.'
    calls = install(monkeypatch, [[first], [correct]])
    assert ai.translate_segments(segments([source]), 'el', 'en') == segments([correct.replace('[[LSREF_A]]', 'LA-27')])
    assert len(calls) == 2
    assert calls[0]['response_schema'] == calls[1]['response_schema']
    assert 'yellow box = κίτρινο κουτί' in calls[1]['messages'][0]['content']
    assert 'Lexical anchors' not in calls[0]['messages'][0]['content']


def test_edge_reference_does_not_activate_combined_mask(monkeypatch):
    source = 'The room is ready.\n\nKeep the reference B-19'
    first = 'Η αίθουσα είναι έτοιμη.'
    second = 'Η αίθουσα είναι έτοιμη.\n\nΚρατήστε την αναφορά [[LSREF_A]]'
    calls = install(monkeypatch, [[first], [second]])
    assert ai.translate_segments(segments([source]), 'el', 'en') == segments([second.replace('[[LSREF_A]]', 'B-19')])
    assert calls[0]['response_schema'] == calls[1]['response_schema']
    assert 'JSON input:' in calls[1]['messages'][1]['content']
