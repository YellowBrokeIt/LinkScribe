"""Development regression: native 46bd40b artifact 17428799179; new replies synthetic."""
from copy import deepcopy
import re
import pytest
import enhancements as ai

MARKER = '[[LSPERM_A]]'
SOURCE_CLAUSE = 'permission had been granted when it had only been requested'
REFERENCE_CLAUSE = 'είχε δοθεί άδεια ενώ αυτή είχε απλώς ζητηθεί'
PROJECTED_CLAUSE = 'η άδεια είχε δοθεί ενώ είχε μόνο ζητηθεί'
SENTENCE = 'If the summary said that ' + SOURCE_CLAUSE + ', they would correct it before showing it to Sofia.'
REFERENCE = 'Αν η περίληψη έλεγε ότι ' + REFERENCE_CLAUSE + ', θα τη διόρθωναν πριν τη δείξουν στη Σοφία.'
ACTUAL = 'Αν η συνοπτική αναφορά είπε ότι η άδεια έχει δοθεί ότι έχει μόνο ζητηθεί, θα το διορθώναν πριν δείξουν το στην Σοφία.'


def test_actual_native_reply_rejected():
    with pytest.raises(ai.EnhancementError, match='requested and granted permission'):
        ai._translation_result([{'text': SENTENCE}], [{'text': ACTUAL}], 'en', 'el')


@pytest.mark.parametrize('noun,greek', [('permission', 'η άδεια'), ('approval', 'η έγκριση'),
    ('consent', 'η συναίνεση'), ('authorization', 'η εξουσιοδότηση'), ('authorisation', 'η εξουσιοδότηση')])
def test_protect_exact_explicit_clause(noun, greek):
    parts = ['They reviewed the minutes.', SENTENCE.replace('permission', noun)]
    before = deepcopy(parts)
    protected, ledger = ai._protect_spent_permission_clause(parts, 'en', 'el')
    assert parts == before and protected[0] == parts[0]
    assert protected[1].replace(MARKER, SOURCE_CLAUSE.replace('permission', noun)) == parts[1]
    assert len(ai._translation_json(protected).encode()) <= ai.MAX_JSON_TRANSLATION_INPUT_BYTES
    replies = ['Εξέτασαν τα πρακτικά.', REFERENCE.replace(REFERENCE_CLAUSE, MARKER)]
    original = deepcopy(replies)
    projected = ai._restore_spent_permission_clause(replies, ledger)
    assert replies == original and projected[0] == replies[0]
    assert projected[1] == REFERENCE.replace(REFERENCE_CLAUSE, greek + ' είχε δοθεί ενώ είχε μόνο ζητηθεί')
    ai._translation_result([{'text': p} for p in parts], [{'text': p} for p in projected], 'en', 'el')


@pytest.mark.parametrize('parts,source,target', [
    ([SENTENCE], 'el', 'en'), ([SENTENCE.replace('had been granted', 'was granted')], 'en', 'el'),
    ([SENTENCE.replace('only been requested', 'been requested')], 'en', 'el'),
    ([SENTENCE.replace('that ', '')], 'en', 'el'), ([SENTENCE, SENTENCE], 'en', 'el'),
    ([SENTENCE, 'Do not copy [[LSPERM_A]].'], 'en', 'el'),
    ([SENTENCE.replace(', they', ' for the interviews, they')], 'en', 'el'),
    ([SENTENCE.replace('that ', 'that ', 1).replace(SOURCE_CLAUSE, 'permission had not been granted when it had only been requested')], 'en', 'el'),
])
def test_unadmitted_clause_keeps_existing_path(parts, source, target):
    assert ai._protect_spent_permission_clause(parts, source, target) is None


@pytest.mark.parametrize('defect', ['actual', 'duplicate', 'moved', 'case', 'adjacent', 'no_complementizer', 'duplicate_relation'])
def test_failed_marker_does_not_save_or_mutate(defect):
    _, ledger = ai._protect_spent_permission_clause(['They reviewed the minutes.', SENTENCE], 'en', 'el')
    replies = ['Εξέτασαν τα πρακτικά.', REFERENCE.replace(REFERENCE_CLAUSE, MARKER)]
    if defect == 'actual': replies[1] = ACTUAL
    if defect == 'duplicate': replies[1] += ' ' + MARKER
    if defect == 'moved': replies[0] += ' ' + MARKER; replies[1] = ACTUAL
    if defect == 'case': replies[1] = replies[1].replace(MARKER, MARKER.lower())
    if defect == 'adjacent': replies[1] = replies[1].replace(MARKER, MARKER + 'λέξη')
    if defect == 'no_complementizer': replies[1] = replies[1].replace('ότι ', '')
    if defect == 'duplicate_relation': replies[1] += ' Η άδεια είχε δοθεί ενώ είχε μόνο ζητηθεί.'
    before = deepcopy(replies)
    with pytest.raises(ai.EnhancementError, match='protected requested and granted permission'):
        ai._restore_spent_permission_clause(replies, ledger)
    assert replies == before


def test_budget_preserved(monkeypatch):
    monkeypatch.setattr(ai, 'MAX_JSON_TRANSLATION_INPUT_BYTES', 20)
    assert ai._protect_spent_permission_clause([SENTENCE], 'en', 'el') is None
