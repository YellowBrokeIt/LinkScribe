"""Conservative weekday range-end regression, without native model calls."""
import pytest
from translation_weekdays import (
    weekday_guidance, weekday_substituted, weekday_recovery_preserved,
)

EN = 'The office is open from Monday to Tuesday.'
EL = 'Το γραφείο λειτουργεί από τη Δευτέρα μέχρι την Τρίτη.'
EN_BAD = EN.replace('Tuesday', 'Thursday')
EL_BAD = EL.replace('Τρίτη', 'Πέμπτη')


@pytest.mark.parametrize('original,wrong,source,target', [
    (EN, EL_BAD, 'en', 'el'),
    (EL, EN_BAD, 'el', 'en'),
    ('We work from Wednesday to Thursday.',
     'Εργαζόμαστε από την Τετάρτη μέχρι το Σάββατο.', 'en', 'el'),
])
def test_changed_range_end(original, wrong, source, target):
    assert weekday_substituted(original, wrong, source, target)


def test_range_guidance_includes_both_days():
    hint = weekday_guidance([EN], 'en', 'el')
    assert 'Monday = Δευτέρα' in hint
    assert 'Tuesday = Τρίτη' in hint


def test_retry_cannot_drop_range_end():
    assert not weekday_recovery_preserved(EN, 'Το γραφείο λειτουργεί τη Δευτέρα.', 'en', 'el')


@pytest.mark.parametrize('original,translated,source,target', [
    (EN, EL, 'en', 'el'), (EL, EN, 'el', 'en'),
    ('I spoke to Tuesday.', 'Μίλησα την Πέμπτη.', 'en', 'el'),
    ('From Monday onward, give the letter to Tuesday.',
     'Από τη Δευτέρα, δώσε το γράμμα στην Πέμπτη.', 'en', 'el'),
    ('The office is open from Monday to Tuesday.',
     'Το γραφείο λειτουργεί από τη Δευτέρα μέχρι την επόμενη ημέρα.', 'en', 'el'),
    ('Συνάντησε την Παρασκευή.', 'He met Paraskevi on Tuesday.', 'el', 'en'),
    ('Πήγε την τρίτη εβδομάδα.', 'He went in the third week, on Monday.', 'el', 'en'),
])
def test_unchanged_or_ambiguous(original, translated, source, target):
    assert not weekday_substituted(original, translated, source, target)


def test_existing_observed_wrong_days_still_detected():
    assert weekday_substituted(
        'Nikos brought the microphones on Tuesday and checked their cables before anyone began recording.',
        'Νίκος φέρνει τα μικρόφωνα τη Δευτέρα και ελέγχει τα καλώδια πριν ξεκινήσει η απομαγνητοαφώνηση.',
        'en', 'el')
    assert weekday_substituted(
        'Η Άννα τον διόρθωσε: δεν είχε ακυρώσει ολόκληρη τη δράση, αλλά μόνο την απογευματινή συνάντηση της Τετάρτης. Η συνάντηση της Πέμπτης θα γινόταν κανονικά.',
        'Anna corrected it: she had not canceled the entire action, but only the Wednesday afternoon meeting. The Friday meeting would proceed as usual.',
        'el', 'en')
