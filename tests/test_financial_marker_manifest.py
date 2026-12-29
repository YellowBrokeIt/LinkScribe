"""Exact-head financial recovery regression; model responses are not new inference."""
import json
from copy import deepcopy

import pytest
import enhancements as ai
from test_translation_copy_recovery import SOURCE, GREEK, MASKED_GREEK, install, segments

# Actual second reply at e0731f8, artifact 15667484621.
CORRUPTED = [
    'Το παρακάτω διαβασμένο δείχνει [[LSAMT_A]] για 2 προϊόντα. Η απόκλιση μεταφοράς είναι [[LSAM:AMT_B]], όχι [[LSAMT_C]].',
    'Η σημείωση αναφέρει Βιτκοιν. Δεν λέει ότι οι ευρώ και οι sats είναι ίδια μονάδα.',
]


def test_exact_inventory_on_existing_retry(monkeypatch):
    source = segments(SOURCE)
    before = deepcopy(source)
    calls = install(monkeypatch, [SOURCE, MASKED_GREEK])
    assert ai.translate_segments(source, 'el', 'en') == segments([GREEK[0], GREEK[1].replace('Βιτκοιν', 'Bitcoin')])
    assert source == before and len(calls) == 2
    system = calls[1]['messages'][0]['content']
    assert '[[LSAMT_...]]' not in system
    inventory = json.loads(system.split('Markers by input id: ', 1)[1].split(' End marker inventory.', 1)[0])
    assert inventory == [{'id': 0, 'markers': ['[[LSAMT_A]]', '[[LSAMT_B]]', '[[LSAMT_C]]']},
                         {'id': 1, 'markers': []}]
    assert 'Μην αλλάξεις' in system
    assert calls[0]['response_schema'] == calls[1]['response_schema']


def test_english_retry_lists_exact_markers(monkeypatch):
    calls = install(monkeypatch, [GREEK, [
        'The receipt shows [[LSAMT_A]] for 2 items. The separate transfer is [[LSAMT_B]], not [[LSAMT_C]].', SOURCE[1]]])
    assert ai.translate_segments(segments(GREEK), 'en', 'el') == segments([SOURCE[0].replace('5,000', '5000'), SOURCE[1]])
    system = calls[1]['messages'][0]['content']
    assert 'Markers by input id: ' in system and '[[LSAMT_...]]' not in system
    assert 'Copy the exact markers' in system


def test_actual_corruption_remains_rejected(monkeypatch):
    calls = install(monkeypatch, [SOURCE, CORRUPTED])
    with pytest.raises(ai.EnhancementError, match='protected financial amount markers'):
        ai.translate_segments(segments(SOURCE), 'el', 'en')
    assert len(calls) == 2


@pytest.mark.parametrize('extra', ['[[LSAM:AMT_B]]', '[[OTHER]]', '[[', ']]'])
def test_no_extra_marker_like_output_even_if_all_expected_markers_present(monkeypatch, extra):
    calls = install(monkeypatch, [SOURCE, [MASKED_GREEK[0], MASKED_GREEK[1] + ' ' + extra]])
    with pytest.raises(ai.EnhancementError, match='protected financial amount markers'):
        ai.translate_segments(segments(SOURCE), 'el', 'en')
    assert len(calls) == 2


@pytest.mark.parametrize('source', ['Use €12.50 in [[notes]].', 'Use €12.50 [[.', 'Use €12.50 ]].'])
def test_reserved_brackets_decline_mask_not_source(source):
    assert ai._protect_financial_amounts([source], [True], 'en', 'el') is None


def test_original_bracketed_text_uses_unmasked_recovery(monkeypatch):
    original = 'The receipt shows €12.50 for the items in [[notes]].'
    target = 'Η απόδειξη δείχνει €12,50 για τα είδη στις [[σημειώσεις]].'
    calls = install(monkeypatch, [[original], [target]])
    assert ai.translate_segments(segments([original]), 'el', 'en') == segments([target])
    assert calls[0]['messages'][1] == calls[1]['messages'][1]
