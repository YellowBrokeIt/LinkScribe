"""Protected weekdays must be separate, exact tokens before restoration."""
import pytest
from translation_weekdays import protect_genitive_weekdays, restore_genitive_weekdays


@pytest.fixture
def protected():
    source = 'Η συνάντηση της Τρίτης, και η συνάντηση της Πέμπτης.'
    result = protect_genitive_weekdays([source], [True], 'el', 'en')
    assert result is not None
    masked, ledger = result
    assert masked == ['Η συνάντηση της [[LSDAY_A]], και η συνάντηση της [[LSDAY_B]].']
    return ledger


@pytest.mark.parametrize('reply', [
    'Meetings on [[LSDAY_A]][[LSDAY_B]].',
    'Meetings on [[[LSDAY_A]]] and [[LSDAY_B]].',
    'Meetings on [[LSDAY_A] and [[LSDAY_B]].',
    'Meetings on [[LSDAY_A]]] and [[LSDAY_B]].',
    'Meetings on [[[LSDAY_A]] and [[LSDAY_B]].',
    'Meetings on [[LSDAY_A]][ and [[LSDAY_B]].',
    'Meetings on ][[LSDAY_A]] and [[LSDAY_B]].',
    'Meetings on [[LSDAY_A]]\u0301 and [[LSDAY_B]].',
    'Meetings on e\u0301[[LSDAY_A]] and [[LSDAY_B]].',
    'Meetings on x[[LSDAY_A]] and [[LSDAY_B]].',
    'Meetings on [[LSDAY_A]]x and [[LSDAY_B]].',
    'Meetings on [[LSDAY_B]] and [[LSDAY_A]].',
    'Meetings on [[LSDAY_A]], Wednesday, and [[LSDAY_B]].',
])
def test_invalid_marker_boundaries_fail_closed(protected, reply):
    with pytest.raises(ValueError, match='original transcript remains available'):
        restore_genitive_weekdays([reply], protected)


@pytest.mark.parametrize('reply, expected', [
    ('Meetings on [[LSDAY_A]] and [[LSDAY_B]].', 'Meetings on Tuesday and Thursday.'),
    ('[[LSDAY_A]] and [[LSDAY_B]] meetings.', 'Tuesday and Thursday meetings.'),
    ("[[LSDAY_A]]'s and [[LSDAY_B]]'s meetings.", "Tuesday's and Thursday's meetings."),
    ('Meetings: ([[LSDAY_A]]), ([[LSDAY_B]]).', 'Meetings: (Tuesday), (Thursday).'),
    ('Meetings on [[LSDAY_A]]/[[LSDAY_B]].', 'Meetings on Tuesday/Thursday.'),
    ('Meetings on “[[LSDAY_A]]” and “[[LSDAY_B]]”.', 'Meetings on “Tuesday” and “Thursday”.'),
])
def test_valid_marker_boundaries_restore_exactly(protected, reply, expected):
    assert restore_genitive_weekdays([reply], protected) == [expected]
