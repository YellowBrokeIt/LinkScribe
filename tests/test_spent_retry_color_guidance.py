"""Proactive lexical guidance after a previous batch consumed recovery."""
from copy import deepcopy

import pytest
import enhancements as ai
from test_translation_reference_recovery import install, segments


@pytest.mark.parametrize('code', ['', ' LA-27'])
@pytest.mark.parametrize('wrong', [False, True])
def test_spent_retry_color_guidance(monkeypatch, code, wrong):
    monkeypatch.setattr(ai, 'MAX_TRANSLATION_BATCH_ITEMS', 1)
    first = 'Maria checked the original recording and saved the file.'
    first_good = 'Η Μαρία έλεγξε την αρχική ηχογράφηση και αποθήκευσε το αρχείο.'
    last = f'Maria will bring the yellow box{code} at 16:30.'
    marker = ' [[LSREF_A]]' if code else ''
    color = 'κόκκινο' if wrong else 'κίτρινο'
    reply = f'Η Μαρία θα φέρει το {color} κουτί{marker} στις 16:30.'
    source = segments([first, last])
    original = deepcopy(source)
    calls = install(monkeypatch, [[first], [first_good], [reply]])
    if wrong:
        with pytest.raises(ai.EnhancementError, match='object color'):
            ai.translate_segments(source, 'el', 'en')
    else:
        assert ai.translate_segments(source, 'el', 'en') == segments([first_good, reply.replace(marker, code) if code else reply])
    assert source == original and len(calls) == 3
    assert 'Lexical anchors' not in calls[0]['messages'][0]['content']
    assert 'yellow box = κίτρινο κουτί' in calls[-1]['messages'][0]['content']
    assert calls[-1]['response_schema'] == calls[0]['response_schema']
    if code:
        assert 'Copy the exact marker [[LSREF_A]]' in calls[-1]['messages'][0]['content']
        assert 'LA-27' not in calls[-1]['messages'][1]['content']


def test_unspent_and_ambiguous_pairs_are_not_guided(monkeypatch):
    monkeypatch.setattr(ai, 'MAX_TRANSLATION_BATCH_ITEMS', 1)
    first = 'Maria will bring the yellow box to the meeting room tomorrow.'
    first_good = 'Η Μαρία θα φέρει το κίτρινο κουτί στην αίθουσα συνεδριάσεων αύριο.'
    second = 'She found a red and blue cable.'
    second_good = 'Βρήκε ένα κόκκινο και μπλε καλώδιο.'
    calls = install(monkeypatch, [[first], [first_good], [second_good]])
    assert ai.translate_segments(segments([first, second]), 'el', 'en') == segments([first_good, second_good])
    assert 'Lexical anchors' not in calls[0]['messages'][0]['content']
    assert 'Lexical anchors' not in calls[-1]['messages'][0]['content']
