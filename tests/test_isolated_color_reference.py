"""Exact archive color recovery from artifact 16007794014; synthetic alternatives."""
from copy import deepcopy

import pytest
import enhancements as ai
from test_translation_reference_recovery import install, segments
from test_translation_color_objects import ARCHIVE_SOURCE

FIRST = 'Πριν κλείσει η συνέντευξη, η Μαρία ανάγνωσε ξανά το πρόγραμμα. Η πρώτη ανάλυση ήταν προγραμματισμένη για 14 Ιουνίου, όχι 4 Ιουνίου. Δύο εθελοντές θα συγκρίναν το αρχικό, το μέσο και το τέλος της κάθε μεγάλης συνέντευξης, ώστε να δεν παραλείψει ένα τελικό παράγραφο. Αν το συμπλήρωμα είπε ότι η άδεια έχθηκε όταν ήτααν απαιτηθεί, θα το διορθώναν πριν παρουσιάσουν το στην Σοφία.\n\nΗ τελική απόφαση αφορούσε το φάκελο LA-27. Θα παραμείνει προσωπικό μέχρι να εγκριθεί από την Σοφία η αποκλειστική του αποδοχή. Αν δεν απαντήσει, ο ομαδικός θα αποφασίσει να αναβάλλει τη δημοσίευση αντί να ερμηνεύσει την αποκλειστική ως συμφωνία. Η τελευταία συνέντευξη θα ξεκινήσει στις 16:30, και η Μαρία θα φέρει το κόκκινο κουτί. Η συνέντευξη έληξε χωρίς εγκρίση για τη δημοσίευση οποιουδήποτε πρόσθετου συνεντεύξεων.'
FAILED = 'Η τελική απόφαση αφορούσε το φάκελο LA-2:27. Θα παραμείνει προσωπικό μέχρι να εγκριθεί από τη Σοφία η διαμετρήση του. Αν δεν απαντήσει, ο ομαδικός θα αποφασίσει να αποσταλεί η δημοσίευση αντί να ερμηνεύσει την αποκλειστικότητα ως συμφωνία. Η τελευταία εξέταση θα ξεκινήσει στις 16:30, και η Μαρία θα φέρει το κίτρινο κουτί. Η συνέντευξη έληξε χωρίς εγκρίση για τη δημοσίευση οποιουδήποτε πρόσθετου συνεντεύξεων.'
CORRECT = 'Η τελική απόφαση αφορούσε τον φάκελο LA-27. Θα παρέμενε ιδιωτικός μέχρι η Σοφία να εγκρίνει ρητά τη δημοσίευσή του. Αν δεν απαντούσε, η ομάδα θα ανέβαλλε τη δημοσίευση αντί να ερμηνεύσει τη σιωπή ως συμφωνία. Η τελευταία συνεδρία ελέγχου θα άρχιζε στις 16:30 και η Μαρία θα έφερνε το κίτρινο κουτί. Η συνάντηση τελείωσε χωρίς έγκριση για τη δημοσίευση επιπλέον συνεντεύξεων.'



def test_actual_retry_corrupted_reference(monkeypatch):
    calls = install(monkeypatch, [[FIRST], [FAILED]])
    with pytest.raises(ai.EnhancementError, match='protected reference markers'):
        ai.translate_segments(segments([ARCHIVE_SOURCE]), 'el', 'en')
    assert len(calls) == 2
    assert calls[1]['messages'][1]['content'] == ARCHIVE_SOURCE.split('\n\n')[1].replace('LA-27', '[[LSREF_A]]')


def test_isolated_color_recovery_retains_reference_and_neighbor(monkeypatch):
    source = segments([ARCHIVE_SOURCE])
    before = deepcopy(source)
    calls = install(monkeypatch, [[FIRST], [CORRECT.replace('LA-27', '[[LSREF_A]]')]])
    assert ai.translate_segments(source, 'el', 'en') == segments([FIRST.split('\n\n')[0] + '\n\n' + CORRECT])
    assert source == before and len(calls) == 2
    retry = calls[1]
    assert retry['messages'][1]['content'] == ARCHIVE_SOURCE.split('\n\n')[1].replace('LA-27', '[[LSREF_A]]')
    assert retry['response_schema'] == calls[0]['response_schema']
    assert 'yellow box = κίτρινο κουτί' in retry['messages'][0]['content']
    assert 'Copy the exact marker [[LSREF_A]] once' in retry['messages'][0]['content']


@pytest.mark.parametrize('bad, reason', [
    (CORRECT, 'protected reference markers'),
    (CORRECT.replace('LA-27', '[[LSREF_A]][[LSREF_A]]'), 'protected reference markers'),
    (CORRECT.replace('LA-27', 'x[[LSREF_A]]'), 'protected reference markers'),
    (CORRECT.replace('LA-27', '[[LSREF_A]]') + ' [[other]]', 'protected reference markers'),
    (CORRECT.replace('LA-27', '[[LSREF_A]]').replace('16:30', '16:03'), 'numeric value'),
    (CORRECT.replace('LA-27', '[[LSREF_A]]').replace('κίτρινο', 'κόκκινο'), 'object color'),
])
def test_mask_does_not_weaken_existing_admission(monkeypatch, bad, reason):
    calls = install(monkeypatch, [[FIRST], [bad]])
    with pytest.raises(ai.EnhancementError, match=reason):
        ai.translate_segments(segments([ARCHIVE_SOURCE]), 'el', 'en')
    assert len(calls) == 2


@pytest.mark.parametrize('paragraph', [
    'LA-27 is on the yellow box.',
    'Bring the yellow box and folder LA-27',
    'Bring the yellow box and folder LA-27 with folder LA-28.',
    'Bring the yellow box and folder LA-27 with [[tag]].',
])
def test_ambiguous_or_reserved_inputs_keep_existing_retry(monkeypatch, paragraph):
    # Edge codes may be split fragments. Multiple codes and reserved markers
    # are not eligible for this single-code, one-paragraph protection.
    source = 'The room is ready.\n\n' + paragraph
    first = 'Η αίθουσα είναι έτοιμη.'
    translated = paragraph.replace('yellow box', 'κίτρινο κουτί')
    # Only inspect the retry; this intentionally mixed-language reply is not
    # a quality claim and may be rejected by independent guards.
    calls = install(monkeypatch, [[first + '\n\n' + translated.replace('κίτρινο', 'κόκκινο')], [translated]])
    try:
        ai.translate_segments(segments([source]), 'el', 'en')
    except ai.EnhancementError:
        pass
    assert len(calls) == 2
    assert '[[LSREF_A]]' not in calls[1]['messages'][1]['content']
