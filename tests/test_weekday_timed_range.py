"""A folded Greek clock qualifier must not hide an explicit range start."""
import unicodedata

import pytest
from translation_weekdays import weekday_guidance, weekday_substituted, weekday_recovery_preserved

EL = 'Το γραφείο θα είναι κλειστό από τη Δευτέρα μέχρι την Τρίτη στις 12.'
EN = 'The office will be closed from Monday until Tuesday at 12.'


@pytest.mark.parametrize('connector', ['μέχρι', 'έως', 'ως'])
@pytest.mark.parametrize('direction', ['el-en', 'en-el'])
def test_first_day_substitution_in_timed_range(connector, direction):
    greek = EL.replace('μέχρι', connector)
    if direction == 'el-en':
        assert weekday_substituted(greek, EN.replace('Monday', 'Wednesday'), 'el', 'en')
    else:
        assert weekday_substituted(EN, greek.replace('τη Δευτέρα', 'την Τετάρτη'), 'en', 'el')


@pytest.mark.parametrize('form', ['NFC', 'NFD'])
def test_guidance_and_retry_require_timed_range_start(form):
    original = unicodedata.normalize(form, EL)
    hint = weekday_guidance([original], 'el', 'en')
    assert 'Monday = Δευτέρα' in hint and 'Tuesday = Τρίτη' in hint
    assert not weekday_recovery_preserved(original, 'Until Tuesday at 12.', 'el', 'en')
    assert weekday_recovery_preserved(original, EN, 'el', 'en')


def test_correct_range_and_ambiguous_names_stay_accepted():
    assert not weekday_substituted(EL, EN, 'el', 'en')
    assert not weekday_substituted(EN, EL, 'en', 'el')
    assert not weekday_guidance(['Από την Παρασκευή μέχρι την Κυριακή στις 12.'], 'el', 'en')
    assert not weekday_guidance(['Από την Τρίτη μέχρι την τρίτη εβδομάδα.'], 'el', 'en')
