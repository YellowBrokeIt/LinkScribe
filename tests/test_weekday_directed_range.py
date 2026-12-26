"""A single explicit from/to range has ordered endpoints, unlike between/and."""
import pytest
from translation_weekdays import weekday_substituted, weekday_recovery_preserved

EN = 'The office is closed from Monday to Tuesday.'
EL = 'Το γραφείο είναι κλειστό από τη Δευτέρα μέχρι την Τρίτη.'
EN_REVERSED = 'The office is closed from Tuesday to Monday.'
EL_REVERSED = 'Το γραφείο είναι κλειστό από την Τρίτη μέχρι τη Δευτέρα.'


@pytest.mark.parametrize('original,wrong,source,target', [
    (EN, EL_REVERSED, 'en', 'el'),
    (EL, EN_REVERSED, 'el', 'en'),
    (EN_REVERSED, EL, 'en', 'el'),
    (EL_REVERSED, EN, 'el', 'en'),
    ('Closed FROM THE MONDAY TO THE TUESDAY.', 'Κλειστά από Τρίτη έως Δευτέρα.', 'en', 'el'),
    ('Κλειστά ΑΠΟ ΤΡΙΤΗ ΩΣ ΔΕΥΤΕΡΑ.', EN, 'el', 'en'),
    (EN, 'Κλειστά από την Τρίτη έως τη Δευτέρα.', 'en', 'el'),
])
def test_directed_range_reversal(original, wrong, source, target):
    assert weekday_substituted(original, wrong, source, target)
    assert not weekday_recovery_preserved(original, wrong, source, target)


@pytest.mark.parametrize('original,translated,source,target', [
    (EN, EL, 'en', 'el'),
    (EL, EN, 'el', 'en'),
    (EN_REVERSED, EL_REVERSED, 'en', 'el'),
    ('Closed between Tuesday and Monday.', EL, 'en', 'el'),
    (EL, 'Closed between Tuesday and Monday.', 'el', 'en'),
    ('Closed from Monday to Tuesday, then from Tuesday to Monday.',
     'Κλειστά από την Τρίτη μέχρι τη Δευτέρα, μετά από τη Δευτέρα μέχρι την Τρίτη.', 'en', 'el'),
    ('Closed from Monday to Tuesday; Monday is a holiday.', EL_REVERSED, 'en', 'el'),
    (EL, "Transferred from Tuesday to Monday's team.", 'el', 'en'),
    (EL, 'Transferred from Tuesdays to Monday.', 'el', 'en'),
    (EN, 'Από την Τρίτη μέχρι τη δεύτερη εβδομάδα. Δευτέρα.', 'en', 'el'),
    ('Closed from Friday to Sunday.', 'Κλειστά από την Κυριακή μέχρι την Παρασκευή.', 'en', 'el'),
    ('Closed from Monday to Monday.', 'Κλειστά από τη Δευτέρα μέχρι τη Δευτέρα.', 'en', 'el'),
])
def test_no_new_reversal_rejection_for_ambiguous_or_unordered_context(original, translated, source, target):
    assert not weekday_substituted(original, translated, source, target)


def test_relative_paraphrase_not_new_substitution():
    assert not weekday_substituted(EN, 'Κλειστά από τη Δευτέρα μέχρι την επόμενη ημέρα.', 'en', 'el')
