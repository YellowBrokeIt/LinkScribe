"""Reject an observed unscoped permission; no new model inference."""
from copy import deepcopy
import json
from pathlib import Path

import enhancements as e
import pytest
from test_greek_summary_length_recovery import run_summary, result

CASE = next(c for c in json.loads((Path(__file__).parent / 'fixtures/summary_quality_cases.json').read_text(encoding='utf-8'))['cases']
            if c['id'] == 'summary-long-el-photo-archive')
SOURCE = 'Από τις 72 διαφορετικές φωτογραφίες, 54 είχαν την απαιτούμενη άδεια για τη συγκεκριμένη δημόσια παρουσίαση.'
# Actual final synthesis, workflow 50480732480, artifact 17308970356.
BAD = 'Τελική επιλογή 54 εικόνες με ελεύθερη χρήση, 6 απορριπτικές και 12 αναμενόμενες απαντήσεις.'


@pytest.mark.parametrize('bad', [BAD, '54 φωτογραφίες έχουν ελεύθερη χρήση.', '54 εικόνες είχαν ελεύθερη χρήση.'])
def test_scope_loss_rejected_in_summary_and_key_points(bad):
    for key in ('summary', 'key_points'):
        fields = {'summary': 'Καταγραφή.', 'key_points': ['Επιλογή.']}
        fields[key] = bad if key == 'summary' else [bad]
        with pytest.raises(e.EnhancementError, match='presentation-specific permission'):
            e._reject_greek_unscoped_permission(CASE['segments'], fields)


@pytest.mark.parametrize('text', [
    '54 εικόνες με άδεια για τη συγκεκριμένη δημόσια παρουσίαση.',
    '54 εικόνες με ελεύθερη χρήση για τη συγκεκριμένη δημόσια παρουσίαση.',
    '54 εικόνες με ελεύθερη χρήση, μόνο για τη συγκεκριμένη παρουσίαση.',
    'Δεν υπάρχουν 54 εικόνες με ελεύθερη χρήση.',
    '«54 εικόνες με ελεύθερη χρήση» είναι λάθος.',
    '54 εικόνες με ελεύθερη χρήση;',
    '53 εικόνες με ελεύθερη χρήση.',
])
def test_qualified_or_different_statement_not_rejected(text):
    e._reject_greek_unscoped_permission([{'text': SOURCE}], {'summary': text, 'key_points': [text]})


@pytest.mark.parametrize('source', [
    '«' + SOURCE + '»',
    SOURCE.replace('φωτογραφίες', 'άδειες'),
    SOURCE.replace('τη συγκεκριμένη δημόσια παρουσίαση', 'κάθε χρήση'),
    SOURCE + ' 54 εικόνες με ελεύθερη χρήση.',
])
def test_unbound_or_conflicting_source_not_used(source):
    e._reject_greek_unscoped_permission([{'text': source}], {'summary': BAD, 'key_points': [BAD]})


def test_direct_pipeline_preserves_source_and_unloads(monkeypatch):
    segments = [{'start': 0., 'end': 10., 'text': SOURCE}]
    before = deepcopy(segments)
    events = []
    with pytest.raises(e.EnhancementError, match='presentation-specific permission'):
        run_summary(monkeypatch, 'el', segments,
                    lambda *_: result(summary=BAD, key_points=[BAD], chapter_title='Εικόνες'), events)
    assert segments == before
    assert events[-1]['phase'] == 'unload'
