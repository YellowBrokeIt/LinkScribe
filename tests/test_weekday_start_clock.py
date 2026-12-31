"""Explicit endpoint clocks must not obscure directed weekday ranges."""
import pytest
from translation_weekdays import weekday_guidance, weekday_substituted, weekday_recovery_preserved


@pytest.mark.parametrize('en_first,el_first,en_last,el_last', [
    ('at 9', 'στις 9', '', ''),
    ('at 09:30', 'στις 09:30', ' at 12:45', ' στις 12:45'),
    ('at 9 a.m.', 'στις 9', ' at 1 pm', ' στις 13'),
])
@pytest.mark.parametrize('source', ['en', 'el'])
def test_reversal(en_first, el_first, en_last, el_last, source):
    en = f'Closed from Monday {en_first} to Tuesday{en_last}.'
    el = f'Κλειστά από τη Δευτέρα {el_first} μέχρι την Τρίτη{el_last}.'
    bad_en = en.replace('Monday', 'Tuesday').replace('to Tuesday', 'to Monday')
    bad_el = el.replace('τη Δευτέρα', 'την Τρίτη').replace('μέχρι την Τρίτη', 'μέχρι τη Δευτέρα')
    if source == 'en':
        original, wrong, correct, target = en, bad_el, el, 'el'
    else:
        original, wrong, correct, target = el, bad_en, en, 'en'
    assert weekday_substituted(original, wrong, source, target)
    assert not weekday_recovery_preserved(original, wrong, source, target)
    assert not weekday_substituted(original, correct, source, target)
    assert weekday_recovery_preserved(original, correct, source, target)


@pytest.mark.parametrize('source', ['en', 'el'])
def test_timed_from_to_end_substitution(source):
    en = 'Closed from Monday at 09:30 to Tuesday at 12:45.'
    el = 'Κλειστά από τη Δευτέρα στις 09:30 μέχρι την Τρίτη στις 12:45.'
    if source == 'en':
        original, wrong, target = en, el.replace('την Τρίτη', 'την Τετάρτη'), 'el'
    else:
        original, wrong, target = el, en.replace('Tuesday', 'Wednesday'), 'en'
    assert weekday_substituted(original, wrong, source, target)
    assert not weekday_recovery_preserved(original, wrong, source, target)
    assert 'Tuesday = Τρίτη' in weekday_guidance([original], source, target)


@pytest.mark.parametrize('en', [
    'Closed from Tuesday at 9 shops to Monday.',
    'Closed from Tuesday at 99:99 to Monday.',
    'Closed from Tuesday at 0 pm to Monday.',
    'Closed between Tuesday at 9 and Monday.',
    'Closed from Tuesday at 9 to Monday at 12 shops.',
    'Closed from Tuesday at 9 to Monday and on Wednesday.',
])
def test_ambiguous_ranges_not_promoted(en):
    assert not weekday_substituted('Κλειστά από τη Δευτέρα μέχρι την Τρίτη.', en, 'el', 'en')
