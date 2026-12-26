"""Preserve direction for explicit English from/through, until and till ranges."""
import pytest
from translation_weekdays import weekday_substituted, weekday_recovery_preserved

EL = 'Το γραφείο είναι κλειστό από τη Δευτέρα μέχρι την Τρίτη.'
EL_REVERSED = 'Το γραφείο είναι κλειστό από την Τρίτη μέχρι τη Δευτέρα.'


@pytest.mark.parametrize('connector', ['through', 'until', 'till'])
@pytest.mark.parametrize('source', ['en', 'el'])
def test_reversed_explicit_range(connector, source):
    if source == 'en':
        original = f'The office is closed from Monday {connector} Tuesday.'
        wrong, target = EL_REVERSED, 'el'
    else:
        original = EL
        wrong, target = f'The office is closed from Tuesday {connector} Monday.', 'en'
    assert weekday_substituted(original, wrong, source, target)
    assert not weekday_recovery_preserved(original, wrong, source, target)


@pytest.mark.parametrize('connector', ['through', 'until', 'till'])
@pytest.mark.parametrize('source', ['en', 'el'])
def test_correct_range_preserved(connector, source):
    en = f'The office is closed from Monday {connector} Tuesday.'
    original, translated, target = (en, EL, 'el') if source == 'en' else (EL, en, 'en')
    assert not weekday_substituted(original, translated, source, target)
    assert weekday_recovery_preserved(original, translated, source, target)


@pytest.mark.parametrize('translated', [
    'Closed between Tuesday and Monday.',
    'Closed from Tuesday through Monday, then from Monday through Tuesday.',
    'Closed from Tuesday through Monday; Tuesday is a holiday.',
    "Closed from Tuesday through Monday's team.",
    'Closed from Tuesdays through Monday.',
    'Closed from Tuesday through Monday afternoon.',
])
def test_ambiguous_or_multiple_ranges_not_newly_rejected(translated):
    assert not weekday_substituted(EL, translated, 'el', 'en')


def test_explicit_range_with_articles_and_case():
    assert weekday_substituted('Closed FROM THE MONDAY THROUGH THE TUESDAY.', EL_REVERSED, 'en', 'el')


def test_ambiguous_greek_name_pair_still_not_rejected():
    assert not weekday_substituted('Closed from Friday through Sunday.',
                                   'Κλειστά από την Κυριακή μέχρι την Παρασκευή.', 'en', 'el')
