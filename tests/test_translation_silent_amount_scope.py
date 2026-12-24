"""Development native artifact 17729128077: silent financial aggregation."""
from copy import deepcopy

import enhancements as ai
import pytest
from test_translation_clipped_satoshi_unit import install, segments, settings

SOURCE = ('The next discussion concerned a receipt showing €12.50 for replacement batteries. '
          'Eleni said that it was not a charge of €125.00 and asked Maria to check the decimal point before entering the amount. '
          'A separate donation was 3000 sats, not 30000 sats. Nobody claimed that the donation and the battery expense had the same value, '
          'and neither amount should be silently combined with the other.')
ACTUAL = ('Το επόμενο συζήτημα αφορούσε μια απόδειξη με €12,50 για ανταλλακτικές μπαταρίες. '
          'Ελένη υποστήριξε ότι δεν ήταν χρέωση €125,00 και ζήτησε από τη Μαρία να ελέγξει το δεκαδικό ψηφίδι πριν εισαγάγει το ποσό. '
          'Ένα αποκλειστικό δωρεά ήταν 3000 σάτ, όχι 30000 σάτ. Κανείς δεν έχει υποστηρίξει ότι η δωρεά και η ανάγκη για μπαταρίες έχουν την ίδια αξία, '
          'και οι δύο ποσόι δεν θα πρέπει να συνδυαστούν ακίνδυνα με το άλλο.')
BAD = 'Οι δύο ποσόι δεν θα πρέπει να συνδυαστούν ακίνδυνα με το άλλο.'
GOOD = 'Κανένα από τα δύο ποσά δεν πρέπει να συνδυαστεί σιωπηρά με το άλλο.'
CLAUSE = 'Neither amount should be silently combined with the other.'
FIXED = ACTUAL.replace(BAD.lower(), GOOD.lower())


def test_actual_native_paragraph_projection():
    source, result = segments([SOURCE]), segments([ACTUAL])
    before = deepcopy((source, result))
    assert ai._translation_result(source, result, 'en', 'el') == segments([FIXED])
    assert FIXED != ACTUAL
    assert (source, result) == before


@pytest.mark.parametrize('before,after,expected', [
    (CLAUSE, BAD, GOOD),
    (CLAUSE.replace('Neither amount', 'Neither of the two amounts'), BAD, GOOD),
    (CLAUSE, BAD.replace('Οι δύο ποσόι', 'Τα δύο ποσά'), GOOD),
    (CLAUSE, BAD.replace('θα πρέπει', 'πρέπει'), GOOD),
    ('There are two sums, and ' + CLAUSE.lower(), 'Υπάρχουν δύο ποσά, και ' + BAD.lower(),
     'Υπάρχουν δύο ποσά, και ' + GOOD.lower()),
    ('Other text.\n\n' + CLAUSE, 'Άλλο κείμενο.\r\n\r\n' + BAD, 'Άλλο κείμενο.\r\n\r\n' + GOOD),
    (CLAUSE + '\n\n"A quotation."', BAD + '\n\n«Μια παράθεση.»', GOOD + '\n\n«Μια παράθεση.»'),
    (CLAUSE, GOOD, GOOD),
])
def test_exact_clause_and_preserved_context(before, after, expected):
    assert ai._restore_silent_amount_scope(before, after) == expected


@pytest.mark.parametrize('before,after', [
    (CLAUSE.replace('silently', 'safely'), BAD),
    (CLAUSE.replace('Neither', 'Either'), BAD),
    (CLAUSE.replace('amount', 'document'), BAD),
    (CLAUSE.replace('should be', 'should not be'), BAD),
    ('If ' + CLAUSE.lower(), BAD),
    ('"' + CLAUSE + '"', BAD),
    (CLAUSE, '«' + BAD + '»'),
    (CLAUSE, "'" + BAD + "'"),
    (CLAUSE + ' They can be safely combined later.', BAD),
    (CLAUSE + ' The other aggregation is permitted.', BAD),
    (CLAUSE + ' ' + CLAUSE, BAD),
    (CLAUSE, BAD + ' ' + BAD),
    (CLAUSE, BAD.replace('Οι δύο ποσόι', 'Τα τρία ποσά')),
    (CLAUSE, BAD.replace('δεν θα πρέπει', 'θα πρέπει')),
    (CLAUSE, BAD.replace('με το άλλο', 'με τα έξοδα')),
    (CLAUSE, BAD + ' Έγινε ακίνδυνα.'),
    (CLAUSE + '\n\nOther text.', BAD),
    (CLAUSE + '\n\nOther text.', 'Άλλο κείμενο.\n\n' + BAD),
])
def test_decline_ambiguous_or_unbound_clauses(before, after):
    assert ai._restore_silent_amount_scope(before, after) == after


def test_actual_reply_projection_does_not_add_model_request(monkeypatch):
    source = segments([SOURCE])
    before = deepcopy(source)
    calls, controls = install(monkeypatch, [[ACTUAL]])
    assert ai.translate_segments(source, 'el', 'en') == segments([FIXED])
    assert source == before and len(calls) == 1 and controls


def test_numeric_guard_still_rejects_changed_amount():
    with pytest.raises(ai.EnhancementError):
        ai._translation_result(segments([SOURCE]), segments([ACTUAL.replace('€125,00', '€1250,00')]), 'en', 'el')


def test_other_translation_directions_are_not_projected():
    assert ai._translation_result(segments([CLAUSE]), segments([BAD]), None, 'el') == segments([BAD])
