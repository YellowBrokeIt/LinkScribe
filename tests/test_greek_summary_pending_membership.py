"""Exact native development replay and conservative pending-membership controls."""
from copy import deepcopy
import json
from pathlib import Path

import enhancements as e
import pytest
from test_greek_summary_length_recovery import run_summary, result

# Actual 4fd493d native response, artifact 17729412872, development fixture.
ACTUAL = [
    'Η Αμαλία διαβάζει παλιό δείγμα ανακοίνωσης που αναφέρει ακύρωση συναντήσεων, εξηγώντας ότι δεν περιγράφει πραγματικό πρόγραμμα.',
    'Επιβεβαιωμένες είναι δύο συναντήσεις, μία από τις οποίες περιμένει απάντηση από εισηγητή και η αίθουσα Β χρησιμοποιείται για την πρώτη.',
    'Η εκκρεμής συνάντηση δεν έχει αποφασιστεί για μεταφορά στο διαδίκτυο, ενώ δεν πρέπει να παρουσιαστεί ως ανακοίνωση.',
    'Η τελική απόφαση είναι να δημοσιευθεί μόνο το πρόγραμμα των δύο επιβεβαιωμένων συναντήσεων με σωστή αίθουσα Β, ενώ η τρίτη προστίθεται μετά την απάντηση του εισηγητή.',
]
FIXED = [ACTUAL[0], ACTUAL[1].replace('μία από τις οποίες', 'μία τρίτη'), *ACTUAL[2:]]


def test_actual_native_projection(monkeypatch):
    corpus = json.loads((Path(__file__).parent / 'fixtures/summary_quality_cases.json').read_text(encoding='utf-8'))
    source = deepcopy(next(c for c in corpus['cases'] if c['id'] == 'summary-el-quotation-and-correction')['segments'])
    before, events = deepcopy(source), []
    fields = dict(sentences=deepcopy(ACTUAL), key_points=[1, 2, 3, 4], chapter_title='Αποφασισμένο πρόγραμμα συναντήσεων')
    original_fields = deepcopy(fields)
    def respond(phase, request):
        assert phase == 'direct'
        return result(**fields)
    saved = run_summary(monkeypatch, 'el', source, respond, events)
    assert saved == {'summary': ' '.join(FIXED), 'key_points': FIXED,
                     'chapters': [{'start': 0.5, 'title': fields['chapter_title']}]}
    assert source == before and fields == original_fields
    assert [event['phase'] for event in events] == ['direct', 'unload']
    assert events[0]['request']['options']['num_predict'] == 768
    assert events[0]['timeout_seconds'] == 240


@pytest.mark.parametrize('count,ordinal,noun,role', [
    ('δύο', 'τρίτη', 'συναντήσεις', 'εισηγητή'),
    ('τρεις', 'τέταρτη', 'παρουσιάσεις', 'διοργανωτή'),
    ('τέσσερις', 'πέμπτη', 'εκδηλώσεις', 'υπεύθυνο'),
])
def test_explicit_corroborated_separate_item(count, ordinal, noun, role):
    turns = [f'Έχουν επιβεβαιωθεί {count} {noun}, ενώ μία {ordinal} περιμένει απάντηση από τον {role}.',
             f'Η {ordinal} θα προστεθεί μετά την απάντηση του {role}.']
    output = [f'Επιβεβαιωμένες είναι {count} {noun}, μία από τις οποίες περιμένει απάντηση από τον {role}.']
    assert e._restore_greek_confirmed_pending_scope(turns, output) == [output[0].replace('μία από τις οποίες', f'μία {ordinal}')]
    assert 'μία από τις οποίες' in output[0]


BASE = ['Έχουν επιβεβαιωθεί δύο συναντήσεις, ενώ μία τρίτη περιμένει απάντηση από τον εισηγητή.',
        'Η τρίτη θα προστεθεί μετά την απάντηση του εισηγητή.']
BAD = 'Επιβεβαιωμένες είναι δύο συναντήσεις, μία από τις οποίες περιμένει απάντηση από εισηγητή.'


@pytest.mark.parametrize('turns', [
    BASE[:1], BASE[::-1], [' '.join(BASE)], BASE + BASE,
    [BASE[0].replace('τρίτη', 'τέταρτη'), BASE[1]],
    [BASE[0], BASE[1].replace('εισηγητή', 'διοργανωτή')],
    [BASE[0].replace('ενώ μία τρίτη', 'ενώ μία από αυτές'), BASE[1]],
    ['«'+BASE[0]+'»', BASE[1]], [BASE[0], '«'+BASE[1]+'»'],
    [BASE[0], BASE[1].replace('θα προστεθεί', 'δεν θα προστεθεί')],
    BASE + ['Η τρίτη επιβεβαιώθηκε.'], BASE + ['Εγκρίθηκε η τρίτη.'],
    BASE + ['Άλλη συνάντηση περιμένει απάντηση.'],
    BASE + ['Έχουν επιβεβαιωθεί δύο παρουσιάσεις.'],
    [BASE[0].replace('απάντηση', 'άδεια'), BASE[1]],
])
def test_no_inference_from_unbound_source(turns):
    assert e._restore_greek_confirmed_pending_scope(turns, [BAD]) == [BAD]


@pytest.mark.parametrize('output', [
    [BAD.replace('δύο', 'τρεις')], [BAD.replace('συναντήσεις', 'παρουσιάσεις')],
    [BAD.replace('εισηγητή', 'υπεύθυνο')], [BAD.replace('μία από τις οποίες', 'μία τρίτη')],
    [BAD.replace('περιμένει', 'δεν περιμένει')], [BAD[:-1] + ';'],
    ['«'+BAD+'»'], [BAD, BAD], ['Μήπως '+BAD],
    [BAD, 'Άλλες δύο παρουσιάσεις, μία από τις οποίες είναι εκκρεμής.'],
])
def test_no_rewrite_of_unbound_output(output):
    assert e._restore_greek_confirmed_pending_scope(BASE, output) == output
