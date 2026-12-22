"""Replay the actual compact synthesis schedule-status defect, not model inference."""
from copy import deepcopy
import json
from pathlib import Path

import enhancements as e
import pytest

# Actual final inference from run 50417193524, artifact 17280978039.
# Independently reproduced verbatim at 644dd78, run 50943881533, artifact 17500059796.
CASE = next(case for case in json.loads(
    (Path(__file__).parent / 'fixtures' / 'summary_quality_cases.json').read_text(encoding='utf-8'))['cases']
            if case['id'] == 'summary-long-el-photo-archive')
SOURCE = ('Την ίδια ώρα επιβεβαιώθηκε η αίθουσα ανάγνωσης του συλλόγου για τις 3 Νοεμβρίου στις 17:30. '
          'Αυτή ήταν η τελική ημερομηνία και ώρα και αντικαθιστούσε την αρχική πρόταση της 26ης Οκτωβρίου.')
CONFIRMED = SOURCE.split('. ', 1)[0] + '.'
BAD = 'Συνάντηση για επιβεβαίωση 3 Νοεμβρίου 17:30.'
ACTUAL = {
    'summary': ('Συνάντηση για ψηφιακό φωτογραφικό αρχείο αθλητικού συλλόγου με 96 αρχεία από παλιές συλλογές. '
                'Τελική δημόσια επιλογή 54 εικόνες από 72 διαφορετικές φωτογραφίες. '
                'Ανώτατο όριο εκτυπώσεων €215, προσφορά €128.40 αρχική εκτίμηση. Συνάντηση 3 Νοεμβρίου 17:30.'),
    'key_points': ['Ομάδα παραλαμβάνει 96 αρχεία από παλιές συλλογές.',
                   'Τελική δημόσια επιλογή 54 εικόνες από 72 φωτογραφίες.',
                   'Ανώτατο όριο εκτυπώσεων €215, προσφορά €128.40 αρχική εκτίμηση.', BAD,
                   'Στις λεζάντες περιγράφονται στα ελληνικά τα στοιχεία που υποστηρίζονται από την εικόνα.',
                   'Οι 54 εικόνες έχουν απαιτούμενη άδεια για δημόσια παρουσίαση.',
                   '6 εικόνες έχουν απόρριψη για δημόσια παρουσίαση.',
                   '12 εικόνες δεν έχουν ακόμη απάντηση για δημόσια παρουσίαση.'],
}


def test_actual_compact_point_preserves_confirmed_status_and_other_output():
    turns = deepcopy(CASE['segments'])
    original = deepcopy(ACTUAL)
    expected = deepcopy(original)
    expected['key_points'][3] = CONFIRMED
    expected['summary'] = expected['summary'].replace('Συνάντηση 3 Νοεμβρίου 17:30.', CONFIRMED)
    assert any(part['text'].startswith(SOURCE) for part in turns)
    e._validate_greek_compact_synthesis(original)
    projected = e._restore_greek_confirmed_schedule_point(turns, original)
    assert projected == expected
    assert original == ACTUAL and turns == CASE['segments']
    e._validate_greek_compact_synthesis(projected)
    assert e._summary_result(projected, [])['key_points'] == expected['key_points']


def response(point=BAD):
    return {'summary': 'Προγραμματίστηκε η παρουσίαση.', 'key_points': [point]}


@pytest.mark.parametrize('point', [BAD, 'Συνάντηση για την επιβεβαίωση στις 3 Νοεμβρίου στις 17:30.'])
def test_only_complete_source_bound_point(point):
    assert e._restore_greek_confirmed_schedule_point([{'text': SOURCE}], response(point)) == response(CONFIRMED)


@pytest.mark.parametrize('point', [BAD.replace('3 Νοεμβρίου', '4 Νοεμβρίου'), BAD.replace('17:30', '17:31'),
                                  BAD[:-1] + ';', 'Ίσως ' + BAD, '«' + BAD + '»',
                                  'Η συνάντηση δεν έγινε στις 3 Νοεμβρίου στις 17:30.',
                                  BAD[:-1] + ' και ενημέρωση των εθελοντών.'])
def test_unbound_or_qualified_point_unchanged(point):
    raw = response(point)
    assert e._restore_greek_confirmed_schedule_point([{'text': SOURCE}], raw) == raw


@pytest.mark.parametrize('turns', [
    [SOURCE.split('. ', 1)[0] + '.', SOURCE.split('. ', 1)[1]],
    [SOURCE, SOURCE], ['«' + SOURCE + '»'], ['Αν ισχύει η πρόταση. ' + SOURCE],
    [SOURCE.replace('26ης Οκτωβρίου', '3 Νοεμβρίου')],
    [SOURCE.replace('τελική ημερομηνία', 'προσωρινή ημερομηνία')],
    [SOURCE.replace('17:30', '17:31')],
    [SOURCE, 'Υπάρχει συνάντηση για την επιβεβαίωση στις 3 Νοεμβρίου στις 17:30.'],
    [SOURCE.replace('ανάγνωσης του συλλόγου', 'α' * 100)],
])
def test_ambiguous_source_or_overlong_projection_unchanged(turns):
    raw = response()
    assert e._restore_greek_confirmed_schedule_point([{'text': text} for text in turns], raw) == raw


@pytest.mark.parametrize('raw', [
    {'summary': BAD, 'key_points': [BAD]},
    {'summary': 'Προγραμματίστηκε η παρουσίαση.', 'key_points': [BAD, BAD]},
    {'summary': 'Προγραμματίστηκε η παρουσίαση.', 'key_points': [BAD, CONFIRMED]},
])
def test_no_duplicate_or_unresolved_prose_projection(raw):
    assert e._restore_greek_confirmed_schedule_point([{'text': SOURCE}], raw) == raw


def test_bare_meeting_sentence_projection_preserves_earlier_meeting_and_source():
    raw = deepcopy(ACTUAL)
    original = deepcopy(raw)
    expected = raw['summary'].replace('Συνάντηση 3 Νοεμβρίου 17:30.', CONFIRMED)
    projected = e._restore_greek_confirmed_schedule_point([{'text': SOURCE}], raw)
    assert projected['summary'] == expected
    assert projected['summary'].startswith('Συνάντηση για ψηφιακό φωτογραφικό αρχείο')
    assert raw == original
    e._validate_greek_compact_synthesis(projected)


@pytest.mark.parametrize('summary', [
    'Συνάντηση 4 Νοεμβρίου 17:30.',
    'Συνάντηση 3 Νοεμβρίου 17:31.',
    'Ίσως συνάντηση 3 Νοεμβρίου 17:30.',
    '«Συνάντηση 3 Νοεμβρίου 17:30.»',
    'Δεν έγινε συνάντηση 3 Νοεμβρίου 17:30.',
    'Συνάντηση 3 Νοεμβρίου 17:30. Συνάντηση 3 Νοεμβρίου 17:30.',
    'Συνάντηση 3 Νοεμβρίου 17:30. ' + CONFIRMED,
    'Α' * 340 + '. Συνάντηση 3 Νοεμβρίου 17:30.',
])
def test_ambiguous_or_over_cap_summary_not_rewritten(summary):
    raw = {'summary': summary, 'key_points': [BAD]}
    projected = e._restore_greek_confirmed_schedule_point([{'text': SOURCE}], raw)
    assert projected['summary'] == summary


@pytest.mark.parametrize('meeting', [
    'Η συνάντηση θα γίνει στις 3 Νοεμβρίου στις 17:30.',
    'Στις 3 Νοεμβρίου θα γίνει συνεδρίαση στις 18:00.',
    'Ραντεβού στις 3 Νοεμβρίου.',
])
def test_source_with_real_meeting_same_day_not_rewritten(meeting):
    raw = deepcopy(ACTUAL)
    projected = e._restore_greek_confirmed_schedule_point([{'text': SOURCE}, {'text': meeting}], raw)
    assert projected == raw


def test_bare_meeting_without_corroborating_misdescribed_point_not_rewritten():
    raw = {'summary': 'Συνάντηση 3 Νοεμβρίου 17:30.', 'key_points': ['Η αίθουσα επιβεβαιώθηκε.']}
    assert e._restore_greek_confirmed_schedule_point([{'text': SOURCE}], raw) == raw


@pytest.mark.parametrize('extra', [
    'Συναντήσεις στις 03 Νοεμβρίου.',
    'Η συνάντηση της 3ης Νοεμβρίου.',
    'ΣΥΝΑΝΤΗΣΗ ΣΤΙΣ 3 ΝΟΕΜΒΡΙΟΥ.',
    'Συναντήσεις στις 3\u00a0Νοεμβρίου.',
    'Συνάντηση 3 Νοεμβρίου.',
])
def test_same_date_variant_preserves_both_fields(extra):
    raw = {'summary': 'Συνάντηση 3 Νοεμβρίου 17:30.', 'key_points': [BAD]}
    original = deepcopy(raw)
    projected = e._restore_greek_confirmed_schedule_point(
        [{'text': SOURCE}, {'text': extra}], raw)
    assert projected == original and raw == original


@pytest.mark.parametrize('extra', [
    'Συνάντηση στις 13 Νοεμβρίου.',
    'Συνεδρίαση στις 23 Νοεμβρίου.',
    'Συνάντηση στις 3 Δεκεμβρίου.',
    'Η ανακοίνωση για τις 3 Νοεμβρίου.',
])
def test_distinct_date_or_nonmeeting_does_not_block_projection(extra):
    raw = {'summary': 'Συνάντηση 3 Νοεμβρίου 17:30.', 'key_points': [BAD]}
    original = deepcopy(raw)
    projected = e._restore_greek_confirmed_schedule_point(
        [{'text': SOURCE}, {'text': extra}], raw)
    assert projected == {'summary': CONFIRMED, 'key_points': [CONFIRMED]}
    assert raw == original
    e._validate_greek_compact_synthesis(projected)
