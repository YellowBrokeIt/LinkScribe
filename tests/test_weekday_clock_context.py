"""Directed timed ranges inside multi-sentence transcript segments."""
import pytest
from translation_weekdays import _directed_range, weekday_substituted, weekday_recovery_preserved, weekday_guidance


@pytest.mark.parametrize('en,el', [
    ('The event runs from Monday to Tuesday at 12:30. Please bring ID.',
     'Η εκδήλωση διαρκεί από την Τρίτη μέχρι τη Δευτέρα στις 12:30. Φέρτε ταυτότητα.'),
    ('From Monday at 09:30 until Tuesday at 12:45, the office is open.',
     'Από την Τρίτη στις 09:30 μέχρι τη Δευτέρα στις 12:45, το γραφείο είναι ανοιχτό.'),
    ('From Monday to Tuesday at 12 p.m. Please register.',
     'Από την Τρίτη μέχρι τη Δευτέρα στις 12. Παρακαλώ εγγραφείτε.'),
    ('From Monday to Tuesday at 12:30! Bring ID.',
     'Από την Τρίτη μέχρι τη Δευτέρα στις 12:30! Φέρτε ταυτότητα.'),
    ('From Monday to Tuesday at 12:30… Please register.',
     'Από την Τρίτη μέχρι τη Δευτέρα στις 12:30… Παρακαλώ εγγραφείτε.'),
])
@pytest.mark.parametrize('source,target', [('en','el'), ('el','en')])
def test_reversal(en, el, source, target):
    original, translated = (en, el) if source == 'en' else (el, en)
    assert weekday_substituted(original, translated, source, target)
    assert not weekday_recovery_preserved(original, translated, source, target)


def test_correct_range_preserved_and_guidance_includes_both():
    en = 'From Monday at 9 to Tuesday at 12:30. Please register.'
    el = 'Από τη Δευτέρα στις 9 μέχρι την Τρίτη στις 12:30. Παρακαλώ εγγραφείτε.'
    assert _directed_range(en, 'en') == _directed_range(el, 'el') == (0, 1)
    assert 'Tuesday = Τρίτη' in weekday_guidance([en], 'en', 'el')
    assert not weekday_substituted(en, el, 'en', 'el')
    assert weekday_recovery_preserved(en, el, 'en', 'el')


@pytest.mark.parametrize('suffix', [
    ' at 12:99. Please register.', ' at 24:00. Please register.',
    ' at 12.5 hours. Please register.', ' at 12:30 units. Please register.',
    ' at 12:30:45. Please register.', ' at 12, 500 people.',
    ' at 12:30. Wednesday is closed.', ' at 12:30.5 Please register.',
])
def test_nonclock_or_multiple_ranges_not_admitted(suffix):
    assert _directed_range('From Monday to Tuesday' + suffix, 'en') is None


@pytest.mark.parametrize('text', [
    'Από την Τρίτη μέχρι την Παρασκευή στις 12:30. Φέρτε ταυτότητα.',
    'Από την τρίτη μέχρι την πέμπτη στις 12:30. Φέρτε ταυτότητα.',
    'Between Monday and Tuesday at 12:30. Please register.',
])
def test_ambiguity_and_unordered_pairs_remain_excluded(text):
    assert _directed_range(text, 'en' if text.startswith('Between') else 'el') is None
