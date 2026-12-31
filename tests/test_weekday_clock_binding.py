"""Explicit endpoint times must remain associated with their original weekdays."""
import pytest
from translation_weekdays import weekday_guidance, weekday_substituted, weekday_recovery_preserved

EN = 'Open from Monday at 09:30 until Tuesday at 18:45.'
EL = 'Ανοιχτά από τη Δευτέρα στις 09:30 μέχρι την Τρίτη στις 18:45.'
EN_SWAPPED = 'Open from Monday at 18:45 until Tuesday at 09:30.'
EL_SWAPPED = 'Ανοιχτά από τη Δευτέρα στις 18:45 μέχρι την Τρίτη στις 09:30.'

@pytest.mark.parametrize('original,translated,source,target', [
    (EN, EL_SWAPPED, 'en', 'el'),
    (EL, EN_SWAPPED, 'el', 'en'),
    (EN + ' Bring ID.', EL_SWAPPED + ' Φέρτε ταυτότητα.', 'en', 'el'),
    (EL.replace('.', ', παρακαλώ.'), EN_SWAPPED.replace('.', ', please.'), 'el', 'en'),
    (EN.replace('until', 'through'), EL_SWAPPED.replace('μέχρι', 'έως'), 'en', 'el'),
    (EL.replace('18:45', '18:30'), EN_SWAPPED.replace('18:45', '18:30'), 'el', 'en'),
])
def test_swapped_clock_binding_is_rejected(original, translated, source, target):
    assert weekday_substituted(original, translated, source, target)
    assert not weekday_recovery_preserved(original, translated, source, target)

@pytest.mark.parametrize('original,translated,source,target', [
    (EN, EL, 'en', 'el'),
    (EL, EN, 'el', 'en'),
    (EN.replace('18:45','09:30'), EL.replace('18:45','09:30'), 'en', 'el'),
    (EN, EL.replace('18:45','18:30'), 'en', 'el'), # distinct numeric check owns changed values
    (EL, 'Open from Monday at 9:30 a.m. until Tuesday at 6:45 p.m.', 'el', 'en'),
    (EN.replace('from Monday at 09:30 until Tuesday','between Monday at 09:30 and Tuesday'), EL_SWAPPED, 'en', 'el'),
    (EN.replace('09:30','09:99'), EL_SWAPPED.replace('09:30','09:99'), 'en', 'el'),
    (EN.replace('09:30','9'), EL_SWAPPED.replace('09:30','9'), 'en', 'el'),
    (EN, EL_SWAPPED + ' Την Τετάρτη κλείνουμε.', 'en', 'el'),
    (EN.replace('Monday','Friday').replace('Tuesday','Sunday'), EL_SWAPPED.replace('Δευτέρα','Παρασκευή').replace('Τρίτη','Κυριακή'), 'en', 'el'),
    (EN.replace('09:30','09:30 a.m.'), EL_SWAPPED, 'en', 'el'),
    (EN, EL_SWAPPED.replace('18:45','18:45:00'), 'en', 'el'),
])
def test_no_new_clock_conflict_when_evidence_is_incomplete_or_valid(original, translated, source, target):
    assert not weekday_substituted(original, translated, source, target)

@pytest.mark.parametrize('text,source,target', [(EN,'en','el'),(EL,'el','en')])
def test_prompt_preserves_clock_association(text, source, target):
    assert 'clock time with its original weekday' in weekday_guidance([text], source, target)

@pytest.mark.parametrize('text,source,target', [
    ('Meet on Monday.', 'en', 'el'),
    ('Από τη Δευτέρα μέχρι την Τρίτη στις 18:45.', 'el', 'en'),
    ('From Monday at 09:30 until Tuesday at 09:30.', 'en', 'el'),
])
def test_unrelated_guidance_unchanged(text, source, target):
    assert 'clock time with its original weekday' not in weekday_guidance([text], source, target)
