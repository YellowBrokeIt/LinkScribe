"""One-digit endpoint hours must not hide a changed weekday association."""
import pytest
from translation_weekdays import weekday_guidance, weekday_substituted, weekday_recovery_preserved

EN = 'Open from Monday at {start} until Tuesday at {end}.'
EL = 'Ανοιχτά από τη Δευτέρα στις {start} μέχρι την Τρίτη στις {end}.'

@pytest.mark.parametrize('first,second,other_first,other_second', [
    ('9:30', '18:45', '18:45', '9:30'),
    ('09:30', '18:45', '18:45', '9:30'),
    ('9:30', '18:45', '18:45', '09:30'),
    ('0:05', '7:10', '07:10', '00:05'),
])
@pytest.mark.parametrize('source,target', [('en','el'), ('el','en')])
def test_swapped_clock_with_optional_padding(first, second, other_first, other_second, source, target):
    templates = {'en': EN, 'el': EL}
    original = templates[source].format(start=first, end=second)
    translated = templates[target].format(start=other_first, end=other_second)
    assert weekday_substituted(original, translated, source, target)
    assert not weekday_recovery_preserved(original, translated, source, target)

@pytest.mark.parametrize('source,target,template', [('en','el',EN), ('el','en',EL)])
def test_unpadded_guidance(source, target, template):
    text = template.format(start='9:30', end='18:45')
    assert 'clock time with its original weekday' in weekday_guidance([text], source, target)

@pytest.mark.parametrize('first,second,other_first,other_second', [
    ('9:30', '18:45', '09:30', '18:45'),
    ('9:30', '09:30', '09:30', '9:30'),
    ('9:30', '18:45', '9:30', '18:30'),  # numeric checks own changed values
    ('9:30', '18:45', '6:45 p.m.', '9:30 a.m.'),  # no meridiem inference
    ('9:99', '18:45', '18:45', '9:99'),
    ('24:00', '18:45', '18:45', '24:00'),
    ('9', '18:45', '18:45', '9'),
    ('009:30', '18:45', '18:45', '009:30'),
    ('9:30', '18:45', '18:45:00', '9:30'),
])
def test_no_new_conflict(first, second, other_first, other_second):
    original = EL.format(start=first, end=second)
    translated = EN.format(start=other_first, end=other_second)
    assert not weekday_substituted(original, translated, 'el', 'en')

def test_equal_times_do_not_trigger_binding_guidance():
    text = EN.format(start='9:30', end='09:30')
    assert 'clock time with its original weekday' not in weekday_guidance([text], 'en', 'el')
