"""Actual b3fa12e transfer mistranslation and synthetic bounded-retry controls."""
from copy import deepcopy
import pytest
import enhancements as ai
from test_translation_clipped_satoshi_unit import SOURCE, ACTUAL, REFERENCE, segments, install, settings

# Exact response from native unit retry in artifact 16766740035.
OBSERVED = 'Η απόδειξη δείχνει €12,50 για 2 προϊόντα. Η αποχώρηση είναι 5.000 sats, όχι 500 sats.'
HINT = 'Financial transfer means'
# Actual 1ea6492 reply after a semantic-only defect, artifact 16817846448.
NATIVE_FIRST = ['Η απόδειξη δείχνει €12,50 για 2 αντικείμενα. Η αποχώρηση είναι 5.000 sats, όχι 500 sats.',
                'Η σημείωση αναφέρει Βιτκόιν. Δεν λέει ότι οι ευρώ και οι sats είναι η ίδια μονάδα.']
NATIVE_RETRY = 'Η απόδειξη δείχνει €12,50 για 2 προϊόντα. Η μεταφορά είναι 5.000 sats, όχι 500 s. '
# Synthetic success, not an actual model response.
PROTECTED = 'Η απόδειξη δείχνει [[LSAMT_A]] για 2 είδη. Η ξεχωριστή μεταφορά είναι [[LSAMT_B]], όχι [[LSAMT_C]].'



def test_actual_unit_recovery_does_not_certify_wrong_transaction(monkeypatch):
    original = segments(SOURCE)
    before = deepcopy(original)
    calls, controls = install(monkeypatch, [ACTUAL, [OBSERVED]])
    with pytest.raises(ai.EnhancementError, match='financial transfer into a departure'):
        ai.translate_segments(original, 'el', 'en')
    assert original == before and len(calls) == 2 and controls
    assert HINT in calls[0]['messages'][0]['content']
    assert HINT in calls[1]['messages'][0]['content']


def test_semantic_only_defect_retries_complete_entry_once(monkeypatch):
    original = segments(SOURCE)
    before = deepcopy(original)
    calls, controls = install(monkeypatch, [[OBSERVED, ACTUAL[1]], [PROTECTED]])
    assert ai.translate_segments(original, 'el', 'en') == segments([REFERENCE, ACTUAL[1].replace('Βιτκόιν', 'Bitcoin')])
    assert original == before and len(calls) == 2 and controls
    assert calls[1]['messages'][1] == {'role': 'user', 'content': 'The receipt shows [[LSAMT_A]] for 2 items. The separate transfer is [[LSAMT_B]], not [[LSAMT_C]].'}
    assert HINT in calls[1]['messages'][0]['content']
    assert calls[1]['format']['properties']['translations']['maxItems'] == 1
    assert calls[0]['options'] == calls[1]['options']


def test_persistent_mistranslation_cannot_consume_second_retry(monkeypatch):
    original = segments(SOURCE)
    before = deepcopy(original)
    calls, _ = install(monkeypatch, [[OBSERVED, ACTUAL[1]], [PROTECTED.replace('μεταφορά', 'αποχώρηση')]])
    with pytest.raises(ai.EnhancementError, match='financial transfer into a departure'):
        ai.translate_segments(original, 'el', 'en')
    assert original == before and len(calls) == 2


def test_two_defects_do_not_trigger_whole_batch_retry(monkeypatch):
    calls, _ = install(monkeypatch, [[OBSERVED, OBSERVED]])
    with pytest.raises(ai.EnhancementError, match='financial transfer into a departure'):
        ai.translate_segments(segments([SOURCE[0], SOURCE[0]]), 'el', 'en')
    assert len(calls) == 1


def test_unrelated_bad_neighbor_prevents_isolation(monkeypatch):
    calls, _ = install(monkeypatch, [[OBSERVED, 'Υπάρχουν 4 βιβλία.']])
    with pytest.raises(ai.EnhancementError):
        ai.translate_segments(segments([SOURCE[0], 'There are 3 books.']), 'el', 'en')
    assert len(calls) == 1


@pytest.mark.parametrize('before,after', [
    ('The transfer was $50.', 'Η αποχώρηση ήταν $50.'),
    ('A transfer of 500 sats was recorded.', 'Καταγράφηκε αποχώρηση των 500 sats.'),
    (SOURCE[0], OBSERVED),
])
def test_conflicting_relation_is_rejected_by_final_validator(before, after):
    assert ai._financial_transfer_conflict(before, after, 'en', 'el')
    with pytest.raises(ai.EnhancementError, match='financial transfer into a departure'):
        ai._translation_result(segments([before]), segments([after]), 'en', 'el')


@pytest.mark.parametrize('before,after', [
    ('The transfer was 2 files and the fee was $50.', 'Η αποχώρηση ήταν 2 αρχεία και η χρέωση $50.'),
    ('The transfer was $50. The departure was at noon.', 'Η μεταφορά ήταν $50. Η αποχώρηση ήταν το μεσημέρι.'),
    ('The transfer was 500 sats.', 'Η συναλλαγή ήταν 500 sats.'),
    ('The transfer was 500 sats.', 'Η μεταφορά ήταν 500 σατόσι.'),
    ('The transfer of 3 people was discussed.', 'Η αποχώρηση των 3 ατόμων συζητήθηκε.'),
    ('The transfer was $50; they discussed departure.', 'Η αποχώρηση ήταν $50.'),
    ('The transfer was 500 sats.', 'Η αποχώρηση ήταν 600 sats.'),
])
def test_nonmatching_and_ambiguous_context_not_flagged(before, after):
    assert not ai._financial_transfer_conflict(before, after, 'en', 'el')


@pytest.mark.parametrize('source', ['The transfer was 2 files and the fee was $50.',
                                  'The transfer was 3 people.', 'The transfer was completed.'])
def test_unrelated_transfer_has_no_financial_hint(source):
    assert HINT not in ai._translation_context_guidance(segments([source]), 'en', 'el')


def test_correct_first_reply_no_extra_call(monkeypatch):
    calls, _ = install(monkeypatch, [[REFERENCE, ACTUAL[1]]])
    assert ai.translate_segments(segments(SOURCE), 'el', 'en') == segments([REFERENCE, ACTUAL[1].replace('Βιτκόιν', 'Bitcoin')])
    assert len(calls) == 1


def test_native_semantic_retry_unit_loss_now_uses_bounded_marker_schema(monkeypatch):
    original = segments(SOURCE)
    before = deepcopy(original)
    calls, controls = install(monkeypatch, [NATIVE_FIRST, [NATIVE_RETRY]])
    with pytest.raises(ai.EnhancementError, match='possibly truncated marker context'):
        ai.translate_segments(original, 'el', 'en')
    assert original == before and len(calls) == 2 and controls
    spec = calls[1]['format']['properties']['translations']['items']
    assert '{0,' in spec['pattern']


def test_native_first_reply_with_synthetic_protected_recovery(monkeypatch):
    calls, _ = install(monkeypatch, [NATIVE_FIRST, [PROTECTED]])
    assert ai.translate_segments(segments(SOURCE), 'el', 'en') == segments([REFERENCE, NATIVE_FIRST[1].replace('Βιτκόιν', 'Bitcoin')])
    assert len(calls) == 2


def test_single_currency_transfer_preserves_raw_retry(monkeypatch):
    source = segments(['The transfer was $50.'])
    calls, _ = install(monkeypatch, [['Η αποχώρηση ήταν $50.'], ['Η μεταφορά ήταν $50.']])
    assert ai.translate_segments(source, 'el', 'en') == segments(['Η μεταφορά ήταν $50.'])
    assert calls[1]['messages'][1]['content'] == source[0]['text']
