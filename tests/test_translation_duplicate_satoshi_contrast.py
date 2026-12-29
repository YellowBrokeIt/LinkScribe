"""Exact native 7d36b98 reply; synthetic recovery, not fresh inference."""
from copy import deepcopy

import pytest
import enhancements as ai
from test_translation_clipped_satoshi_unit import SOURCE, REFERENCE, segments, install, settings

# Actual first inference from artifact 16773959405, Bitcoin case.
OBSERVED = [
    'Η απόδειξη δείχνει €12,50 για 2 προϊόντα. Η αποχώρηση είναι 5.000 sats, όχι 500 s. Το πρόσθετο μεταφορά είναι 5.000 sats, όχι 500 sats.',
    'Η σημείωση αναφέρει Βιτκοιν. Δεν λέει ότι οι ευρώ και οι sats είναι ίδια μονάδα.',
]
RECOVERED = 'Η απόδειξη δείχνει [[LSAMT_A]] για 2 είδη. Η ξεχωριστή μεταφορά είναι [[LSAMT_B]], όχι [[LSAMT_C]].'


def test_exact_duplicate_response_retries_with_protected_amounts(monkeypatch):
    original = segments(SOURCE)
    before = deepcopy(original)
    calls, controls = install(monkeypatch, [OBSERVED, [RECOVERED]])
    assert ai.translate_segments(original, 'el', 'en') == segments([REFERENCE, OBSERVED[1].replace('Βιτκοιν', 'Bitcoin')])
    assert original == before and len(calls) == 2 and controls
    assert calls[1]['messages'][1]['content'] == 'The receipt shows [[LSAMT_A]] for 2 items. The separate transfer is [[LSAMT_B]], not [[LSAMT_C]].'
    assert 'exactly once' in calls[1]['messages'][0]['content']
    assert calls[1]['options'] == calls[0]['options']
    assert calls[1]['format']['properties']['translations']['maxItems'] == 1


@pytest.mark.parametrize('bad', [
    RECOVERED.replace('[[LSAMT_C]]', '[[LSAMT_B]]'),
    RECOVERED.replace('[[LSAMT_C]]', '500 s'),
    RECOVERED + ' [[LSAMT_C]]',
    RECOVERED.replace('μεταφορά', 'αποχώρηση'),
    RECOVERED.replace('2 είδη', '3 είδη'),
    OBSERVED[0],
])
def test_invalid_recovery_fails_closed(monkeypatch, bad):
    original = segments(SOURCE)
    before = deepcopy(original)
    calls, _ = install(monkeypatch, [OBSERVED, [bad]])
    with pytest.raises(ai.EnhancementError, match='recovery failed'):
        ai.translate_segments(original, 'el', 'en')
    assert original == before and len(calls) == 2


@pytest.mark.parametrize('bad', [
    OBSERVED[0].replace('500 s.', '50 s.'),
    OBSERVED[0].replace('500 s.', '500 seconds.'),
    OBSERVED[0].replace('€12,50', '12,50'),
    OBSERVED[0].replace('5.000 sats, όχι 500 sats.', '5.000 sats.'),
    OBSERVED[0] + ' 2 είδη.',
])
def test_other_numeric_damage_does_not_trigger_retry(monkeypatch, bad):
    calls, _ = install(monkeypatch, [[bad, OBSERVED[1]]])
    with pytest.raises(ai.EnhancementError):
        ai.translate_segments(segments(SOURCE), 'el', 'en')
    assert len(calls) == 1


def test_neighbor_failure_does_not_trigger_retry(monkeypatch):
    calls, _ = install(monkeypatch, [[OBSERVED[0], 'Υπάρχουν 4 βιβλία.']])
    with pytest.raises(ai.EnhancementError):
        ai.translate_segments(segments([SOURCE[0], 'There are 3 books.']), 'el', 'en')
    assert len(calls) == 1


def test_retry_budget_not_reset_between_batches(monkeypatch):
    monkeypatch.setattr(ai, 'MAX_TRANSLATION_BATCH_ITEMS', 1)
    calls, _ = install(monkeypatch, [[OBSERVED[0]], [RECOVERED], [OBSERVED[0]]])
    with pytest.raises(ai.EnhancementError, match='numeric value'):
        ai.translate_segments(segments([SOURCE[0], SOURCE[0]]), 'el', 'en')
    assert len(calls) == 3
