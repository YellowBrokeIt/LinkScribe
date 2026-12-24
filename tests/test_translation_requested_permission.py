"""Development archive regression: actual c8de315 artifact 16937688863.
Successful alternate replies below are synthetic, not native quality evidence.
"""
from copy import deepcopy

import enhancements as ai
import pytest
from test_translation_near_copy import install, segments

SOURCE = ('Before closing the meeting, Maria read the schedule again. The first review was planned for 14 June, not 4 June. '
          'Two volunteers would compare the beginning, middle and end of each long interview so that a missing final paragraph would not go unnoticed. '
          'If the summary said that permission had been granted when it had only been requested, they would correct it before showing it to Sofia.')
ACTUAL = ('Πριν κλείσει η συνεδρίαση, η Μαρία ανάγνει ξανά το πρόγραμμα. Το πρώτο συνεδρία ελέγχου ήταν προγραμματισμένο για 14 Ιουνίου, όχι 4 Ιουνίου. '
          'Δύο επιστρατικοί θα συγκρίναν το αρχικό, το μέσο και το τέλος του κάθε μακρύ συνέντευξη, ώστε να δεν παραλείψει ένα παράγραφο τελικού. '
          'Αν η συνοπτική αναφορά είπε ότι η άδεια έχει επιτραπεί όταν ήτα: θα το διορθώναν πριν δείξουν το στην Σοφία.')
GOOD = ('Πριν κλείσει η συνάντηση, η Μαρία διάβασε ξανά το πρόγραμμα. Ο πρώτος έλεγχος είχε προγραμματιστεί για τις 14 Ιουνίου, όχι τις 4 Ιουνίου. '
        'Δύο εθελοντές θα συνέκριναν την αρχή, τη μέση και το τέλος κάθε μεγάλης συνέντευξης ώστε να μη διαφύγει μια τελική παράγραφος. '
        'Αν η σύνοψη έλεγε ότι η άδεια είχε δοθεί ενώ είχε απλώς ζητηθεί, θα τη διόρθωναν πριν τη δείξουν στη Σοφία.')
CLAUSE = 'If the summary said that permission had been granted when it had only been requested, they would correct it.'
BAD_CLAUSE = 'Αν η συνοπτική αναφορά είπε ότι η άδεια έχει επιτραπεί όταν ήτα: θα το διορθώναν.'
GOOD_CLAUSE = 'Αν η σύνοψη έλεγε ότι η άδεια είχε δοθεί ενώ είχε απλώς ζητηθεί, θα τη διόρθωναν.'


def test_actual_archive_paragraph_rejected():
    source, result = segments(SOURCE), segments(ACTUAL)
    before = deepcopy((source, result))
    with pytest.raises(ai.EnhancementError, match='requested and granted permission'):
        ai._translation_result(source, result, 'en', 'el')
    assert (source, result) == before


@pytest.mark.parametrize('before,after,expected', [
    (CLAUSE, BAD_CLAUSE, True),
    (CLAUSE, GOOD_CLAUSE, False),
    ('Approval was given when it was only requested.', 'Η έγκριση είχε δοθεί.', True),
    ('Consent has been granted although it has merely been sought.', 'Η συγκατάθεση είχε δοθεί ενώ εκκρεμούσε το αίτημα.', False),
    (CLAUSE, 'Αν η σύνοψη έλεγε ότι δόθηκε άδεια ενώ ήταν ακόμη υπό εξέταση, θα τη διόρθωναν.', False),
    (CLAUSE, 'Αν η σύνοψη έλεγε ότι δόθηκε άδεια ενώ αναμενόταν η έγκριση, θα τη διόρθωναν.', False),
    ('Permission was granted.', 'Η άδεια δόθηκε.', False),
    ('They requested approval.', 'Ζήτησαν έγκριση.', False),
    ('The article had been granted an award when it had only been requested.', 'Το άρθρο είχε βραβευτεί.', False),
    ('They asked a question.\n\n' + CLAUSE, 'Έκαναν μια ερώτηση και ζήτησαν απάντηση.\n\n' + BAD_CLAUSE, True),
    (CLAUSE + '\n\nThey asked a question.', GOOD_CLAUSE + '\n\nΈκαναν μια ερώτηση.', False),
])
def test_scope_and_paraphrases(before, after, expected):
    assert ai._missing_requested_permission([before], [after], 'en', 'el') is expected
    assert not ai._missing_requested_permission([before], [after], None, 'el')
    assert not ai._missing_requested_permission([before], [after], 'el', 'en')


def test_hint_only_for_explicit_contrast():
    assert 'Permission status: requested' in ai._translation_context_guidance(segments(CLAUSE), 'en', 'el')
    assert 'Permission status: requested' not in ai._translation_context_guidance(segments('Permission was granted.'), 'en', 'el')


def test_recovery_uses_existing_single_allowance(monkeypatch):
    calls = install(monkeypatch, [[BAD_CLAUSE], [GOOD_CLAUSE]])
    original = segments(CLAUSE)
    before = deepcopy(original)
    assert ai.translate_segments(original, 'el', 'en') == segments(GOOD_CLAUSE)
    assert original == before and len(calls) == 2
    assert 'Permission status: requested' in calls[0]['messages'][0]['content']
    assert 'Permission status: requested' in calls[1]['messages'][0]['content']


def test_correct_initial_does_not_retry(monkeypatch):
    calls = install(monkeypatch, [[GOOD_CLAUSE]])
    assert ai.translate_segments(segments(CLAUSE), 'el', 'en') == segments(GOOD_CLAUSE)
    assert len(calls) == 1


def test_repeated_loss_is_not_saved(monkeypatch):
    calls = install(monkeypatch, [[BAD_CLAUSE], [BAD_CLAUSE]])
    with pytest.raises(ai.EnhancementError, match='requested and granted permission'):
        ai.translate_segments(segments(CLAUSE), 'el', 'en')
    assert len(calls) == 2


def test_spent_allowance_does_not_retry_again(monkeypatch):
    monkeypatch.setattr(ai, 'MAX_TRANSLATION_BATCH_ITEMS', 1)
    calls = install(monkeypatch, [[BAD_CLAUSE], [GOOD_CLAUSE], [BAD_CLAUSE]])
    original = segments(CLAUSE, CLAUSE)
    before = deepcopy(original)
    with pytest.raises(ai.EnhancementError, match='requested and granted permission'):
        ai.translate_segments(original, 'el', 'en')
    assert len(calls) == 3 and original == before

# Actual exact-head 5f52cbd native output restored a request word but lost
# the relation between the two states (artifact 16949120200, paragraph 7).
ACTUAL_AMBIGUOUS = ('Πριν κλείσει η συνεδρίαση, η Μαρία ανάγνωσε ξανά το πρόγραμμα. Το πρώτο συνεδρία ελέγχου ήταν προγραμματισμένο για 14 Ιουνίου, όχι 4 Ιουνίου. '
                    'Δύο επιστρατικοί θα συγκρίναν το αρχικό, το μέσο και το τέλος του κάθε μακρύς συνέντευξης, ώστε να δεν παραλείψει ένα παράγραφο τελικού. '
                    'Αν η συνοπτική αναφορά είπε ότι η άδεια έχει δοθεί ότι έχει ζητηθεί, θα το διορθώσουν πριν δείξουν το στη Σοφία.')


def test_actual_request_word_without_contrast_is_rejected():
    with pytest.raises(ai.EnhancementError, match='requested and granted permission'):
        ai._translation_result(segments(SOURCE), segments(ACTUAL_AMBIGUOUS), 'en', 'el')


@pytest.mark.parametrize('reply,missing', [
    ('Η άδεια είχε δοθεί ότι είχε ζητηθεί.', True),
    ('Η άδεια είχε δοθεί και είχε ζητηθεί.', True),
    ('Η άδεια είχε δοθεί ότι είχε μόνο ζητηθεί.', True),
    ('Αν η περίληψη έλεγε ότι είχε δοθεί άδεια ότι αυτή είχε απλώς ζητηθεί, θα τη διόρθωναν.', True),
    ('Αν η περίληψη έλεγε ότι είχε δοθεί άδεια ενώ αυτή είχε απλώς ζητηθεί, θα τη διόρθωναν.', False),
    ('Η αναφορά έλεγε ότι είχε δοθεί άδεια αντί να αναφέρει ότι είχε μόνο ζητηθεί.', False),
    ('Ενώ διάβαζαν το πρόγραμμα, άρχισε η συνάντηση. Η άδεια είχε δοθεί ότι είχε ζητηθεί.', True),
    ('Η άδεια είχε δοθεί ενώ είχε ζητηθεί.', False),
    ('Η άδεια είχε δοθεί, αλλά είχε απλώς ζητηθεί.', False),
    ('Η άδεια είχε δοθεί. Στην πραγματικότητα εκκρεμούσε το αίτημα.', False),
    ('Η αναφορά έλεγε ότι δόθηκε άδεια αντί να αναφέρει ότι είχε ζητηθεί.', False),
    ('Η άδεια είχε ζητηθεί μόνο, δεν είχε δοθεί.', False),
    ('Η άδεια είχε δοθεί παρότι εκκρεμούσε η έγκριση.', False),
])
def test_contrast_requires_local_relation_not_just_request_word(reply, missing):
    assert ai._missing_requested_permission([CLAUSE], [reply], 'en', 'el') is missing


def test_ambiguous_request_relation_uses_existing_recovery(monkeypatch):
    ambiguous = 'Αν η σύνοψη έλεγε ότι η άδεια έχει δοθεί ότι έχει ζητηθεί, θα τη διόρθωναν.'
    calls = install(monkeypatch, [[ambiguous], [GOOD_CLAUSE]])
    assert ai.translate_segments(segments(CLAUSE), 'el', 'en') == segments(GOOD_CLAUSE)
    assert len(calls) == 2
