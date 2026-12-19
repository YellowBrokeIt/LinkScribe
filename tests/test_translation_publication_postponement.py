"""Actual archive QA artifact 16933511742; recovery alternatives synthetic."""
from copy import deepcopy

import enhancements as ai
import pytest
from test_translation_near_copy import install, segments

SOURCE = ('The final decision concerned folder LA-27. It would remain private until Sofia explicitly approved its release. '
          'If she did not respond, the team would postpone publication rather than interpret silence as agreement. '
          'The last review session would begin at 16:30, and Maria would bring the yellow box. '
          'The meeting ended without approval to publish any additional interviews.')
OBSERVED = ('Η τελική απόφαση αφορούσε το φάκελο LA-27. Θα παραμείνει διακριτικό μέχρι που η Σοφία επικυρώσει εξάπλυση του. '
            'Αν δεν απαντήσει, οι ομάδες θα αναβαίνουν δημοσίευση αντί να ερμηνεύσουν τη σιωπή ως συμφωνία. '
            'Η τελευταία συνεδρία ελέγχου θα ξεκινήσει στις 16:30, και η Μαρία θα φέρει το κίτρινο κουτί. '
            'Η συνάντηση έληξε χωρίς εγκρίση για δημοσίευση περισσότερων συνεντεύξεων.')
BEFORE = 'If she did not respond, the team would postpone publication rather than interpret silence as agreement.'
BAD = 'Αν δεν απαντήσει, οι ομάδες θα αναβαίνουν δημοσίευση αντί να ερμηνεύσουν τη σιωπή ως συμφωνία.'
GOOD = 'Αν δεν απαντούσε, η ομάδα θα ανέβαλλε τη δημοσίευση αντί να ερμηνεύσει τη σιωπή ως συμφωνία.'


def test_actual_final_paragraph_rejected():
    original, translated = segments(SOURCE), segments(OBSERVED)
    unchanged = deepcopy((original, translated))
    with pytest.raises(ai.EnhancementError, match='changed postponing publication'):
        ai._translation_result(original, translated, 'en', 'el')
    assert (original, translated) == unchanged


@pytest.mark.parametrize('before,after,source,target,expected', [
    (BEFORE, BAD, 'en', 'el', True),
    (BEFORE, GOOD, 'en', 'el', False),
    ('We deferred the release.', 'Αναβαίνουμε τη δημοσιοποίηση.', 'en', 'el', True),
    ('We delayed publication.', 'Μεταθέσαμε τη δημοσίευση.', 'en', 'el', False),
    ('We will postpone publication.', 'Η δημοσίευση θα γίνει αργότερα.', 'en', 'el', False),
    ('We will upload the article.', 'Θα αναβαίνουν δημοσίευση.', 'en', 'el', False),
    ('We postpone publication and climb the stairs.', 'Αναβάλλουμε τη δημοσίευση και ανεβαίνουμε τις σκάλες.', 'en', 'el', False),
    ('We postpone publication.', 'Ανεβαίνουμε τις σκάλες.', 'en', 'el', False),
    ('We postpone publication.\n\nWe upload another article.', 'Αναβάλλουμε τη δημοσίευση.\n\nΑναβαίνουν δημοσίευση.', 'en', 'el', False),
    ('We postpone publication.\n\nWe climb the stairs.', 'Αναβαίνουν δημοσίευση.\n\nΑνεβαίνουμε τις σκάλες.', 'en', 'el', True),
    (BEFORE, BAD, None, 'el', False),
])
def test_explicit_conflict_only(before, after, source, target, expected):
    assert ai._publication_postponement_conflict([before], [after], source, target) is expected


def test_request_local_hint():
    assert 'Postponing publication means' in ai._translation_context_guidance(segments(BEFORE), 'en', 'el')
    assert 'Postponing publication means' not in ai._translation_context_guidance(segments('The article was uploaded.'), 'en', 'el')


def test_existing_retry_recovers(monkeypatch):
    calls = install(monkeypatch, [[BAD], [GOOD]])
    original = segments(BEFORE)
    unchanged = deepcopy(original)
    assert ai.translate_segments(original, 'el', 'en') == segments(GOOD)
    assert len(calls) == 2 and original == unchanged


def test_repeated_conflict_rejected(monkeypatch):
    calls = install(monkeypatch, [[BAD], [BAD]])
    original = segments(BEFORE)
    unchanged = deepcopy(original)
    with pytest.raises(ai.EnhancementError, match='changed postponing publication'):
        ai.translate_segments(original, 'el', 'en')
    assert len(calls) == 2 and original == unchanged


def test_spent_recovery_does_not_add_call(monkeypatch):
    monkeypatch.setattr(ai, 'MAX_TRANSLATION_BATCH_ITEMS', 1)
    calls = install(monkeypatch, [[BEFORE], [GOOD], [BAD]])
    original = segments(BEFORE, BEFORE)
    unchanged = deepcopy(original)
    with pytest.raises(ai.EnhancementError, match='changed postponing publication'):
        ai.translate_segments(original, 'el', 'en')
    assert len(calls) == 3 and original == unchanged
