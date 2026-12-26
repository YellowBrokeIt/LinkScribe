"""Explicit between/and weekday ranges; no inference or date-order claim."""
import pytest
from translation_weekdays import weekday_guidance, weekday_substituted, weekday_recovery_preserved

EN = 'The office will open between Monday and Tuesday.'
EL = 'Το γραφείο θα ανοίξει από τη Δευτέρα μέχρι την Τρίτη.'


@pytest.mark.parametrize('original,wrong,source,target', [
    (EN, EL.replace('Τρίτη', 'Πέμπτη'), 'en', 'el'),
    (EN, EL.replace('τη Δευτέρα', 'την Τετάρτη'), 'en', 'el'),
    (EL, EN.replace('Tuesday', 'Thursday'), 'el', 'en'),
    (EL, EN.replace('Monday', 'Wednesday'), 'el', 'en'),
])
def test_range_substitution(original, wrong, source, target):
    assert weekday_substituted(original, wrong, source, target)


@pytest.mark.parametrize('text', [EN, 'BETWEEN MONDAY AND TUESDAY.', 'between the Monday and the Tuesday.'])
def test_guidance(text):
    hint = weekday_guidance([text], 'en', 'el')
    assert 'Monday = Δευτέρα' in hint and 'Tuesday = Τρίτη' in hint


@pytest.mark.parametrize('translated', ['Μέχρι την Τρίτη.', 'Από τη Δευτέρα.'])
def test_retry_requires_both_endpoints(translated):
    assert not weekday_recovery_preserved(EN, translated, 'en', 'el')


@pytest.mark.parametrize('text', [
    'The conversation was between Monday and Alice.',
    'The dispute was between Alice and Tuesday.',
    'The comparison was between Monday and Tuesdayish.',
    "The dispute was between Monday and Tuesday's team.",
    'The dispute was between Monday and Tuesday’s team.',
    'The difference between Mondays and Tuesday is unclear.',
    'Alice and Tuesday agreed.',
])
def test_no_new_ambiguous_guidance(text):
    assert weekday_guidance([text], 'en', 'el') == ''


def test_existing_correct_range_and_relative_paraphrase():
    assert not weekday_substituted(EN, EL, 'en', 'el')
    assert not weekday_substituted(EL, EN, 'el', 'en')
    assert not weekday_substituted(EN, 'Από τη Δευτέρα μέχρι την επόμενη ημέρα.', 'en', 'el')
    assert weekday_recovery_preserved(EN, EL, 'en', 'el')


def test_greek_first_day_guidance_and_retry():
    hint = weekday_guidance([EL], 'el', 'en')
    assert 'Monday = Δευτέρα' in hint and 'Tuesday = Τρίτη' in hint
    assert not weekday_recovery_preserved(EL, 'Until Tuesday.', 'el', 'en')


@pytest.mark.parametrize('text', [
    'Από την Τρίτη μέχρι την τρίτη εβδομάδα.',
    'Από την Παρασκευή μέχρι την Κυριακή.',
])
def test_greek_range_does_not_infer_ambiguous_names_or_ordinals(text):
    assert weekday_guidance([text], 'el', 'en') == ''
