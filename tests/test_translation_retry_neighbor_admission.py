"""Counterfactual mixed failures based on retained d9c24d9 model replies.

The color substitution and the number contamination are actual observations
in different requests; combined failures below are synthetic controls.
"""
from copy import deepcopy
import json
import pytest
import enhancements as ai
from test_translation_color_objects import SOURCE, ACTUAL, GOOD
from test_translation_partial_copy import EN, EL, install, segments


@pytest.mark.parametrize('bad_time', ['18:31', '18:03'])
def test_color_retry_does_not_keep_neighbor_with_changed_time(monkeypatch, bad_time):
    bad = [*ACTUAL[:2], ACTUAL[2].replace('18:30', bad_time)]
    original = segments(SOURCE)
    before = deepcopy(original)
    calls = install(monkeypatch, [bad, GOOD])
    assert ai.translate_segments(original, 'el', 'en') == segments(GOOD)
    assert original == before and len(calls) == 2
    assert calls[1]['response_schema']['properties']['translations']['maxItems'] == 3
    assert SOURCE[2] in calls[1]['messages'][1]['content']


def test_partial_copy_retry_does_not_keep_damaged_numeric_neighbor(monkeypatch):
    source = ['The room has 3 chairs.', EN, 'Anna']
    initial = ['Η αίθουσα έχει 4 καρέκλες.', EN, 'Anna']
    corrected = ['Η αίθουσα έχει 3 καρέκλες.', EL, 'Anna']
    calls = install(monkeypatch, [initial, corrected])
    assert ai.translate_segments(segments(source), 'el', 'en') == segments(corrected)
    assert len(calls) == 2
    assert calls[1]['response_schema']['properties']['translations']['minItems'] == 3
    assert json.loads(calls[1]['messages'][1]['content'].split('JSON input: ', 1)[1])[0]['text'] == source[0]


def test_failed_full_retry_does_not_publish_numeric_damage(monkeypatch):
    initial = [*ACTUAL[:2], ACTUAL[2].replace('18:30', '18:31')]
    corrected = [GOOD[0], *initial[1:]]
    calls = install(monkeypatch, [initial, corrected])
    original = segments(SOURCE)
    before = deepcopy(original)
    with pytest.raises(ai.EnhancementError, match='numeric value'):
        ai.translate_segments(original, 'el', 'en')
    assert original == before and len(calls) == 2


def test_partial_retry_keeps_benign_unchanged_name(monkeypatch):
    calls = install(monkeypatch, [['Γεια.', EN, 'Anna'], [EL]])
    assert ai.translate_segments(segments(['Hello.', EN, 'Anna']), 'el', 'en') == segments(['Γεια.', EL, 'Anna'])
    assert len(calls) == 2
    assert calls[1]['response_schema']['properties']['translations']['maxItems'] == 1


def test_color_retry_does_not_keep_wrong_financial_unit(monkeypatch):
    source = ['A blue cable.', 'The receipt shows €12.50.']
    first = ['Ένα πράσινο καλώδιο.', 'Η απόδειξη δείχνει $12,50.']
    corrected = ['Ένα μπλε καλώδιο.', 'Η απόδειξη δείχνει €12,50.']
    calls = install(monkeypatch, [first, corrected])
    assert ai.translate_segments(segments(source), 'el', 'en') == segments(corrected)
    assert len(calls) == 2
    assert calls[1]['response_schema']['properties']['translations']['maxItems'] == 2


def test_reverse_color_retry_does_not_keep_changed_number(monkeypatch):
    source = ['Ένα μπλε καλώδιο.', 'Η αίθουσα έχει 3 καρέκλες.']
    first = ['A green cable.', 'The room has 4 chairs.']
    corrected = ['A blue cable.', 'The room has 3 chairs.']
    calls = install(monkeypatch, [first, corrected])
    assert ai.translate_segments(segments(source), 'en', 'el') == segments(corrected)
    assert len(calls) == 2
    assert calls[1]['response_schema']['properties']['translations']['maxItems'] == 2


def test_color_retry_keeps_group_with_benign_unchanged_name(monkeypatch):
    source = ['A blue cable.', 'The room is ready.', 'Anna']
    first = ['Ένα πράσινο καλώδιο.', 'Η αίθουσα είναι έτοιμη.', 'Anna']
    corrected = ['Ένα μπλε καλώδιο.', *first[1:]]
    calls = install(monkeypatch, [first, [corrected[0]]])
    assert ai.translate_segments(segments(source), 'el', 'en') == segments(corrected)
    assert len(calls) == 2
    assert calls[1]['response_schema']['properties']['translations']['maxItems'] == 1
