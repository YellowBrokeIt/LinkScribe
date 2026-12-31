"""A terminal clock qualifier must not hide a reversed directed weekday range."""
import pytest
from translation_weekdays import weekday_substituted, weekday_recovery_preserved


@pytest.mark.parametrize('en_clock,el_clock', [('at 12', 'στις 12'), ('at 12:30', 'στις 12:30'), ('at 9 am', 'στις 9'), ('at 23:59', 'στις 23:59')])
@pytest.mark.parametrize('source', ['en', 'el'])
def test_reversal_with_terminal_clock(en_clock, el_clock, source):
    en = f'Closed from Monday until Tuesday {en_clock}.'
    el = f'Κλειστά από τη Δευτέρα μέχρι την Τρίτη {el_clock}.'
    if source == 'en':
        original, wrong, correct, target = en, el.replace('τη Δευτέρα μέχρι την Τρίτη', 'την Τρίτη μέχρι τη Δευτέρα'), el, 'el'
    else:
        original, wrong, correct, target = el, en.replace('Monday until Tuesday', 'Tuesday until Monday'), en, 'en'
    assert weekday_substituted(original, wrong, source, target)
    assert not weekday_recovery_preserved(original, wrong, source, target)
    assert not weekday_substituted(original, correct, source, target)
    assert weekday_recovery_preserved(original, correct, source, target)


@pytest.mark.parametrize('suffix', ['at 12 shops.', "at 12 people's homes.", 'at 99:99.', 'afternoon.', "'s team."])
def test_ambiguous_endpoint_not_promoted(suffix):
    assert not weekday_substituted('Κλειστά από τη Δευτέρα μέχρι την Τρίτη.',
                                   f'Closed from Tuesday until Monday {suffix}', 'el', 'en')


def test_unordered_and_ambiguous_names_still_not_promoted():
    assert not weekday_substituted('Closed between Tuesday and Monday at 12.',
                                   'Κλειστά από τη Δευτέρα μέχρι την Τρίτη στις 12.', 'en', 'el')
    assert not weekday_substituted('Closed from Friday until Sunday at 12.',
                                   'Κλειστά από την Κυριακή μέχρι την Παρασκευή στις 12.', 'en', 'el')
