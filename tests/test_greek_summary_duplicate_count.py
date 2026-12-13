"""Source-bound duplicate count recovery; no simulated response is model evidence."""
from copy import deepcopy

import enhancements as e
import pytest
from test_greek_summary_extractive_recovery import exposed_case
import evaluate_summary_quality as qa

# Actual d85ad84 long Greek summary artifact 16644884576, compact map #1.
SELECTED = ('[0.5s] [speaker="Speaker 2"] Η Κλειώ άνοιξε τη συνάντηση για το ψηφιακό φωτογραφικό '
            'αρχείο του αθλητικού συλλόγου. Η ομάδα είχε παραλάβει 96 αρχεία από παλιές συλλογές '
            'και ήθελε να οργανώσει μια μικρή δημόσια παρουσίαση.')
ACTOR = 'Ο Ευθύμης ανέλαβε την καταγραφή των αρχείων και τον έλεγχο των διπλοτύπων.'
COUNT = 'Βρήκε 24 επιπλέον αντίγραφα εικόνων που υπήρχαν ήδη στη συλλογή, οπότε οι διαφορετικές φωτογραφίες ήταν 72.'
PAIR = ACTOR + ' ' + COUNT


@pytest.fixture(autouse=True)
def opt_in_trial():
    token = e._SUMMARY_DUPLICATE_COUNT_TRIAL.set(True)
    try:
        yield
    finally:
        e._SUMMARY_DUPLICATE_COUNT_TRIAL.reset(token)


def first_group():
    segments = exposed_case()['segments']
    group = e._summary_source_chunks(segments, source_language='el')[0]
    return group, e._compact_map_choices(group, segments)


def test_actual_omitted_count_is_retained_with_actor_and_protected():
    group, choices = first_group()
    before = deepcopy(group)
    expected = e._summary_prefix(group[1]) + PAIR
    assert SELECTED in choices and expected in choices
    selections = e._compact_bound_source_selections(SELECTED, choices, group)
    assert [entry[0] for entry in selections] == [e._compact_selected_note_text(SELECTED),
                                                  e._compact_selected_note_text(expected)]
    notes = [entry[0] for entry in selections]
    fixed = {note for note, excerpt, original in selections if e._duplicate_count_source_note(excerpt, original)}
    assert fixed == {notes[1]}
    assert list(e._summary_reduction_groups(notes, fixed)) == [([notes[0]], False), ([notes[1]], True)]
    assert all(len(note.encode()) <= e.MAX_SUMMARY_NOTE_BYTES for note in notes)
    assert group == before


@pytest.mark.parametrize('choice,expected', [(4, [10]), (5, [5]), (10, [10]), (11, [11]), (6, [10, 6])])
def test_existing_choice_is_expanded_only_if_no_context_is_lost(choice, expected):
    group, choices = first_group()
    assert [note for note, _, _ in e._compact_bound_source_selections(choices[choice], choices, group)] == [
        e._compact_selected_note_text(choices[i]) for i in expected]


def test_missing_or_ambiguous_binding_never_adds_source():
    group, choices = first_group()
    pair = e._summary_prefix(group[1]) + PAIR
    assert e._compact_bound_source_selections('not a choice', choices, group) == []
    for options, parts in [(tuple(c for c in choices if c != pair), group),
                           (choices, group + [group[1]]),
                           (choices + (pair.replace('[45.5s]', '[90.5s]'),),
                            group + [{**group[1], 'start': 90.5}])]:
        assert [x[0] for x in e._compact_bound_source_selections(SELECTED, options, parts)] == [
            e._compact_selected_note_text(SELECTED)]


@pytest.mark.parametrize('source', [
    COUNT.replace('24', '2,24'), COUNT.replace('72.', '72,5.'), COUNT.replace('72.', '72:30.'),
    COUNT.replace('οπότε', 'και'), COUNT.replace('διαφορετικές', 'μεγάλες'),
    COUNT.replace('24 επιπλέον αντίγραφα', '24 φωτογραφίες'),
    COUNT.replace('72.', '72;'), COUNT[:-1], '«' + COUNT + '»',
    COUNT + ' ' + COUNT, COUNT + ' ' + COUNT.replace('24', '30'),
    'Ποιος τα έλεγξε; ' + COUNT,
    'Οι διαφορετικές φωτογραφίες ήταν 72, οπότε βρήκε 24 επιπλέον αντίγραφα.',
])
def test_not_a_unique_complete_explicit_count_contrast(source):
    assert e._duplicate_count_source_span(source) is None
    assert not e._duplicate_count_source_note(source, source)
    assert qa.expected_duplicate_count_span(source) is None
    assert not qa.expected_duplicate_count_note(source, source)


@pytest.mark.parametrize('source', [COUNT, COUNT.replace('24', '16').replace('72', '53'),
    'Υπήρχαν 15 διπλότυπα, επομένως τα διαφορετικά αρχεία ήταν 80.',
    'Υπήρχαν 15 αντίγραφα, άρα οι διαφορετικοί τίτλοι είναι 80.'])
def test_other_explicit_count_statements_are_not_fixture_specific(source):
    assert e._duplicate_count_source_span(source) == (0, len(source), 0)
    assert e._duplicate_count_source_note(source, source)
    assert not e._duplicate_count_source_note(source[:-1], source)
    assert qa.expected_duplicate_count_span(source) == (0, len(source), 0)
    assert qa.expected_duplicate_count_note(source, source)
    assert not qa.expected_duplicate_count_note(source[:-1], source)


def test_default_path_keeps_actual_parent_selection():
    group, choices = first_group()
    token = e._SUMMARY_DUPLICATE_COUNT_TRIAL.set(False)
    try:
        assert [x[0] for x in e._compact_bound_source_selections(SELECTED, choices, group)] == [
            e._compact_selected_note_text(SELECTED)]
    finally:
        e._SUMMARY_DUPLICATE_COUNT_TRIAL.reset(token)
