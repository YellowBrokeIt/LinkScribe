"""Clock pairs are atomic; equivalent explicit meridiems preserve their value."""
import copy

import pytest

import enhancements as ai


@pytest.mark.parametrize('before,after,source,target', [
    ('Αν δεν απαντούσε μέχρι τις 18:45 της Δευτέρας, θα περίμεναν· δεν θα θεωρούσαν τη σιωπή της αποδοχή.',
     'If she did not respond by 6:45 p.m. on Monday, they would wait; they would not consider her silence to be acceptance.', 'el', 'en'),
    ('At 12:30 a.m. and 12:30 p.m.', 'Στις 00:30 και 12:30.', 'en', 'el'),
    ('At 6:45 PM.', 'Στις 18:45.', 'en', 'el'),
    ('Στις 6:45 μ.μ. και στις 7:15 π.μ.', 'At 18:45 and 07:15.', 'el', 'en'),
    ('The meeting is at 08:30.', 'Η συνάντηση είναι στις 8:30.', 'en', 'el'),
    ('At 18:45, the amount was €12.50.', 'Στις 6:45 μ.μ., το ποσό ήταν €12,50.', 'en', 'el'),
    ('Use code B-19 and 5,000 sats.', 'Χρησιμοποιήστε B-19 και 5.000 sats.', 'en', 'el'),
    ('The duration is 1:02:30.', 'Η διάρκεια είναι 1:02:30.', 'en', 'el'),
    ('The ratio is 18:45.', 'Η αναλογία είναι 18:45.', 'en', 'el'),
    ('At 18:45, the ratio is 18:45.', 'Στις 6:45 μ.μ., η αναλογία είναι 18:45.', 'en', 'el'),
    ('At 18:45.', 'Ώρα έναρξης: 18:45.', 'en', 'el'),
])
def test_equivalent_clock_values(before, after, source, target):
    a = [{'text': before, 'start': 0, 'end': 3, 'speaker': 'A'}]
    b = [{**a[0], 'text': after}]
    saved = copy.deepcopy((a, b))
    ai._check_translation_numbers(a, b, source, target)
    assert (a, b) == saved


@pytest.mark.parametrize('before,after', [
    ('At 18:30 and 10:45.', 'Στις 18:45 και 10:30.'),
    ('At 18:45.', 'Στις 6:45 π.μ.'),
    ('At 18:45.', 'Στις 6:45.'),
    ('At 6:45 p.m.', 'Στις 6:45 π.μ.'),
    ('At 18:45.', 'Στις 18:45 μ.μ.'),
    ('At 18:45.', 'Στις 18:54.'),
    ('At 18:45.', 'Οι αριθμοί είναι 18 και 45.'),
    ('The counts are 18 and 45.', 'Στις 18:45.'),
    ('At 18:45 and 18:45.', 'Στις 18:45.'),
    ('At 18:45 the fee was €12.50.', 'Στις 6:45 μ.μ. το ποσό ήταν €125,00.'),
    ('At -08:30.', 'Στις 08:30.'),
    ('At 18:45.', 'Στις 18:45:00.'),
    ('The ratio is 18:45.', 'Η αναλογία είναι 6:45 μ.μ.'),
    ('The ratio is 6:45.', 'Η αναλογία είναι 6:45 π.μ.'),
    ('The ratio is 18:45 and the meeting is at 18:45.', 'Η αναλογία είναι 6:45 μ.μ. και η συνάντηση στις 6:45 μ.μ.'),
])
def test_changed_clock_or_quantity_is_rejected(before, after):
    with pytest.raises(ai.EnhancementError, match='numeric value'):
        ai._check_translation_numbers([{'text': before}], [{'text': after}], 'en', 'el')


def test_unknown_source_does_not_infer_meridiem_equivalence():
    with pytest.raises(ai.EnhancementError, match='numeric value'):
        ai._check_translation_numbers([{'text': '18:45'}], [{'text': '6:45 p.m.'}], None, 'en')


def test_frozen_evaluator_indicators_stay_unchanged():
    assert ai._translation_number_signature('18:45', 'el') == (
        ('number', '', 18), ('number', '', 45))
