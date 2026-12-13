"""Scheduling controls for the separated-turn exact-source trial."""
import pytest
import enhancements as e
import evaluate_summary_quality as qa

TURN = ('[speaker="Speaker 1"] Οι βασικές λεζάντες θα γράφονταν στα ελληνικά. '
        'Όταν μια επιγραφή μέσα στην εικόνα ήταν σε άλλη γλώσσα, θα μπορούσε να προστεθεί '
        'εξήγηση μόνο αφού ελεγχόταν η ανάγνωση. Δεν θα επινοούσαν μια τοποθεσία από ένα '
        'δυσανάγνωστο γράμμα. Ο Μιχάλης θα κρατούσε ξεχωριστό αντίγραφο με μεγαλύτερη '
        'ανάλυση για τις δύσκολες περιπτώσεις, ενώ η Κλειώ θα σημείωνε ποιες λεζάντες '
        'χρειάζονταν ακόμη έλεγχο πριν από την εκτύπωση.')
NEIGHBOR = 'Ομάδα ζητάει ανάγνωση υλικού χωρίς πλησιάζει υπερβολικά οθόνης.'


def test_isolates_observed_source_turn_and_preserves_every_other_note():
    group, suffix = [TURN, NEIGHBOR], ['Αργότερα.']
    actual = e._compact_isolate_separated_turn(group, suffix, group + suffix, {TURN}, set(), set())
    assert actual == ([TURN], [NEIGHBOR, *suffix])
    assert actual[0] + actual[1] == group + suffix
    assert group == [TURN, NEIGHBOR] and suffix == ['Αργότερα.']
    choices = e._separated_turn_choices(TURN)
    assert len(choices) == 4
    assert e._separated_turn_schema(choices) == qa.expected_separated_turn_schema(TURN)
    assert all(choice.startswith('[speaker="Speaker 1"] ') for choice in choices)
    assert any('μόνο αφού ελεγχόταν η ανάγνωση.' in choice for choice in choices)


@pytest.mark.parametrize('case', ['unbound', 'duplicate', 'prior', 'stalled', 'singleton', 'later', 'unquoted-incomplete', 'quoted', 'digit-contrast-too-wide'])
def test_does_not_change_unsafe_or_ineligible_groups(case):
    turn = TURN
    if case == 'unquoted-incomplete': turn += ' ατελής'
    if case == 'quoted': turn += ' «Παράθεμα».'
    if case == 'digit-contrast-too-wide': turn = '1 γεγονός. ' + 'α' * 180 + '. 2 γεγονότα.'
    group = [turn, NEIGHBOR] if case != 'singleton' else [turn]
    if case == 'later': group.reverse()
    suffix = ['Αργότερα.']
    notes = group + suffix + ([turn] if case == 'duplicate' else [])
    separated = set() if case == 'unbound' else {turn}
    previous = {turn} if case == 'prior' else set()
    stalled = {((turn,), False)} if case == 'stalled' else set()
    assert e._compact_isolate_separated_turn(group, suffix, notes, separated, previous, stalled) == (group, suffix)


def test_experiment_disabled_by_default():
    assert not e._SUMMARY_SEPARATED_TURN_FIRST_TRIAL.get()
