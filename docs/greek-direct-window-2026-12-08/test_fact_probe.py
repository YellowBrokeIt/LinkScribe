"""Deterministic controls for the isolated fact-array screen."""
from copy import deepcopy
import json
import pytest
import fact_probe as p


def fixture():
    return next(c['segments'] for c in json.loads(p.CORPUS.read_text(encoding='utf-8'))['cases'] if c['id'] == p.CASE)


FACTS = [
    'Η ομάδα παρέλαβε 96 αρχεία.',
    'Η ημερομηνία 26 Οκτωβρίου δεν είχε επιβεβαιωθεί.',
    'Ο Ευθύμης βρήκε 24 διπλότυπα και 72 διαφορετικές φωτογραφίες.',
    'Η Δανάη συγκέντρωνε άδειες, χωρίς αυτόματη άδεια δημόσιας ανάρτησης.',
]


def test_exact_window_and_one_call(monkeypatch):
    source = fixture()
    before = deepcopy(source)
    group, text = p.first_window(source)
    assert len(text.encode()) == 2412
    assert len(group) == 3
    calls = []
    def model(system, actual, **kwargs):
        calls.append((system, actual, kwargs))
        return {'facts': FACTS}
    monkeypatch.setattr(p.e, '_summary_call', model)
    assert p.experiment(source) == FACTS
    assert calls == [(p.PROMPT, text, {'response_schema': p.schema()})]
    assert source == before
    assert set(p.schema()['properties']) == {'facts'}


@pytest.mark.parametrize('bad', [None, {}, {'summary': 'Σύνοψη του αποσπάσματος', 'key_points': FACTS, 'chapter_title': 'Τίτλος'},
    {'facts': FACTS[:2]}, {'facts': FACTS + [FACTS[0]]}, {'facts': FACTS + ['Σύνοψη του αποσπάσματος.']},
    {'facts': FACTS + ['Ατελής πρόταση']}, {'facts': FACTS + ['α'*319+'.']},
    {'facts': FACTS + ['Άλλος αριθμός 999.']}, {'facts': FACTS[:2] + [FACTS[3]]},
    {'facts': FACTS + ['Ατελής πρόταση..']}, {'facts': FACTS + [None]}, {'facts': FACTS, 'title': 'extra'}])
def test_reject_invalid_or_incomplete_development_response(bad):
    group, _ = p.first_window(fixture())
    with pytest.raises((ValueError, p.e.EnhancementError)):
        p.admit(bad, group)


def test_segment_experiment_real_admission(monkeypatch):
    source = fixture()
    before = deepcopy(source)
    group, _ = p.first_window(source)
    replies = [
        ['Η ομάδα παρέλαβε 96 αρχεία.', 'Η ημερομηνία 26 Οκτωβρίου δεν επιβεβαιώθηκε.'],
        ['Ο Ευθύμης βρήκε 24 διπλότυπα.', 'Οι διαφορετικές φωτογραφίες ήταν 72.'],
        ['Η Δανάη συγκέντρωνε τις άδειες.', 'Δεν ήταν όλες οι 72 φωτογραφίες έτοιμες για δημοσίευση.'],
    ]
    calls = []
    def model(system, actual, **kwargs):
        calls.append((actual, kwargs))
        return {'facts': replies[len(calls)-1]}
    monkeypatch.setattr(p.e, '_summary_call', model)
    assert p.segment_experiment(source) == sum(replies, [])
    assert [item[0] for item in calls] == [part['text'] for part in group]
    assert source == before


def test_segment_experiment_rejects_moved_number(monkeypatch):
    source = fixture()
    calls = []
    def model(system, actual, **kwargs):
        calls.append(actual)
        return {'facts': ['Η ομάδα παρέλαβε 24 αρχεία.', 'Η ημερομηνία 26 Οκτωβρίου δεν επιβεβαιώθηκε.']}
    monkeypatch.setattr(p.e, '_summary_call', model)
    with pytest.raises(ValueError, match='Source number coverage'):
        p.segment_experiment(source)
    assert len(calls) == 1
