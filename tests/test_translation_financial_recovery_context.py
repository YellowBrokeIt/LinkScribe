"""Captured 1f713a9 inference, positive recovery terminology and marker units."""
from copy import deepcopy
import pytest
import enhancements as ai
from test_translation_clipped_satoshi_unit import SOURCE, REFERENCE, segments, install, settings

# Actual artifact 16801780656, both inference replies (not synthetic).
ACTUAL = [['Η απόδειξη δείχνει €12,50 για 2 προϊόντα. Η αποχώρηση είναι 5.000 sats, όχι 500 s. Το πρόσθετο μεταφορά είναι 5.000 sats, όχι 500 sats.', 'Η σημείωση αναφέρει Βιτκοιν. Δεν λέει ότι οι ευρώ και οι sats είναι ίδια μονάδα.'], ['Η απόδειξη δείχνει [[LSAMT_A]] για 2 προϊόντα. Η αποχώρηση είναι [[LSAMT_B]], όχι [[LSAMT_C]].']]


def test_captured_wrong_transfer_remains_rejected(monkeypatch):
    original = segments(SOURCE)
    before = deepcopy(original)
    calls, controls = install(monkeypatch, ACTUAL)
    with pytest.raises(ai.EnhancementError, match='financial transfer into a departure'):
        ai.translate_segments(original, 'el', 'en')
    assert original == before and len(calls) == 2 and controls
    hint = calls[1]['messages'][0]['content']
    assert 'αποχώρηση' not in hint and '(departure)' not in hint
    assert 'Financial transfer means μεταφορά χρημάτων' in hint
    assert '[[LSAMT_A]]: euros' in hint
    assert '[[LSAMT_B]]: satoshis' in hint and '[[LSAMT_C]]: satoshis' in hint
    assert 'never abbreviate it to s' not in hint
    assert calls[1]['messages'][1]['content'] == 'The receipt shows [[LSAMT_A]] for 2 items. The separate transfer is [[LSAMT_B]], not [[LSAMT_C]].'


def test_synthetic_success_preserves_all_original_data(monkeypatch):
    original = segments(SOURCE)
    before = deepcopy(original)
    corrected = 'Η απόδειξη δείχνει [[LSAMT_A]] για 2 είδη. Η ξεχωριστή μεταφορά είναι [[LSAMT_B]], όχι [[LSAMT_C]].'
    calls, controls = install(monkeypatch, [ACTUAL[0], [corrected]])
    assert ai.translate_segments(original, 'el', 'en') == segments([REFERENCE, ACTUAL[0][1].replace('Βιτκοιν', 'Bitcoin')])
    assert original == before and len(calls) == 2 and controls
    assert calls[0]['options'] == calls[1]['options']
    assert 'αποχώρηση' not in calls[1]['messages'][0]['content']


def test_unprotected_transfer_retry_uses_positive_gloss(monkeypatch):
    source = 'The transfer was 500 sats.'
    wrong = 'Η αποχώρηση ήταν 500 sats.'
    correct = 'Η μεταφορά ήταν 500 sats.'
    calls, _ = install(monkeypatch, [[wrong], [correct]])
    assert ai.translate_segments(segments([source]), 'el', 'en') == segments([correct])
    assert 'αποχώρηση' not in calls[1]['messages'][0]['content']
    assert 'LSAMT' not in calls[1]['messages'][0]['content']
    assert calls[1]['messages'][1]['content'] == source


def test_nonfinancial_context_unchanged():
    sample = segments(['The transfer was 2 files and the fee was $50.'])
    assert ai._translation_context_guidance(sample, 'en', 'el', financial_recovery=True) == ai._translation_context_guidance(sample, 'en', 'el')


@pytest.mark.parametrize('core, expected', [
    ('The transfer was $50.', '[[LSAMT_A]]: dollars'),
    ('The transfer was £50.', '[[LSAMT_A]]: pounds sterling'),
    ('The transfer was 500 sats.', '[[LSAMT_A]]: satoshis'),
])
def test_marker_context_is_derived_from_actual_units(core, expected):
    _, ledger = ai._protect_financial_amounts([core], [True], 'en', 'el')
    hint = ai._financial_recovery_unit_guidance(ledger, 'el')
    assert expected in hint and '50' not in hint
