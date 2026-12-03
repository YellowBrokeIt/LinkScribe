"""Offline controls, not evidence of model accuracy."""
import pytest
import qa_compact_window_summary as q


GOOD = {'key_points': ['Παραλήφθηκαν 96 αρχεία.', 'Οι διαφορετικές φωτογραφίες ήταν 72.'],
        'chapter_title': 'Καταγραφή αρχείου'}


def test_single_generation_preserves_all_facts_and_main_point():
    result = q.validate(GOOD, {'start': 0.5}, 'el')
    assert result == {'summary': ' '.join(GOOD['key_points']),
                      'key_points': GOOD['key_points'][:1],
                      'chapters': [{'start': 0.5, 'title': GOOD['chapter_title']}]}
    schema = q.schema()
    assert set(schema['required']) == set(GOOD)
    assert set(schema['properties']) == set(GOOD)
    assert schema['properties']['key_points']['maxItems'] == 3
    assert 'summary' not in q.prompt('el')
    assert q.ai.MAX_SUMMARY_INTERMEDIATE_PREDICT == 384


@pytest.mark.parametrize('bad', [
    {'key_points': []}, {'key_points': ['Η ημερομηνία δεν είχε']},
    {'key_points': ['No Greek.']}, {'key_points': ['Παραλήφθηκαν 96 αρχεία.'] * 2},
    {'key_points': ['Παραλήφθηκαν 96 αρχεία.'] * 4}, {'key_points': ['Καταγραφή αρχείου.']},
    {'chapter_title': ''}, {'chapter_title': 'English'}, {'chapter_title': 'α' * 121},
    {'key_points': ['α' * 901 + '.']}, {'summary': 'extra'},
    {'key_points': ['Παραλήφθηκαν 96 αρχεία.', 'Ατελής δεύτερη']},
])
def test_reject_invalid_facts(bad):
    with pytest.raises((ValueError, q.ai.EnhancementError)):
        q.validate({**GOOD, **bad}, {'start': 0.5}, 'el')


def test_no_accidental_english_run():
    with pytest.raises(ValueError):
        q.prompt('en')
    with pytest.raises(ValueError):
        q.validate(GOOD, {'start': 0.5}, 'en')
