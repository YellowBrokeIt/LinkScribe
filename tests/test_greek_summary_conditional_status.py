"""Actual f9587a8 false structural pass and counterfactual controls, not inference."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

import pytest
import enhancements as e
import evaluate_summary_quality as evaluator
from test_greek_summary_length_recovery import run_summary, result

CASE = next(c for c in json.loads((Path(__file__).parent / 'fixtures/summary_quality_cases.json').read_text(encoding='utf-8'))['cases']
            if c['id'] == 'summary-el-workshop-counts')
# Actual QA run 48579867242, artifact 16424052318; response content SHA256 below.
ACTUAL = {
    'sentences': [
        'Η Χριστίνα οργανώνει εργαστήριο επισκευής ποδηλάτων με ελέγχουμενα έξι ποδήλατα, από τα οποία τέσσερα ήταν έτοιμα για χρήση.',
        'Ο Πέτρος εξετάζει φρένα και η Ευγενία κρατά κατάλογο συμμετεχόντων, ενώ η παραγγελία νέων καλωδίων δεν έχει σταλεί λόγω αναμονής της τελικής προσφοράς.',
        'Η προσφορά για τα δύο ποδήλατα είναι €39.60, αλλά το ποσό δεν έχει πληρωθεί και η παράδοση αναβλήθηκε αν ο προμηθευτής δεν επιβεβαιώσει τη διαθεσιμότητα.',
        'Τα τέσσερα έτοιμα ποδήλατα θα παραληφθούν, ενώ τα δύο άλλα παραμένουν στο εργαστήριο, χωρίς ακύρωση της συνολικής δράσης.',
    ],
    'key_points': [1, 2, 3, 4],
    'chapter_title': 'Εργαστήριο ποδηλάτων: Επισκευή και παράδοση',
}
CONDITION = 'ο προμηθευτής δεν επιβεβαιώσει τη διαθεσιμότητα'
SOURCE = f'Αν {CONDITION}, η παράδοση των δύο ποδηλάτων θα αναβληθεί.'
BAD = f'Η παράδοση αναβλήθηκε αν {CONDITION}.'


def test_actual_response_fingerprint():
    assert hashlib.sha256(json.dumps(ACTUAL, ensure_ascii=False, indent=2).encode()).hexdigest() == 'a5d4e29c9f5cb5ee0590d72d63d7962db5142081f3f15f7f7fecffe14881c232'
    assert SOURCE in ' '.join(s['text'] for s in CASE['segments'])


@pytest.mark.parametrize('bad', [True, False])
def test_actual_direct_reply_and_counterfactual_future(monkeypatch, bad):
    case = deepcopy(CASE)
    original = deepcopy(case)
    fields = deepcopy(ACTUAL)
    if not bad:
        # Only the tense is repaired for this control; not semantic approval.
        fields['sentences'][2] = fields['sentences'][2].replace('αναβλήθηκε', 'θα αναβληθεί')
    calls = []
    if bad:
        with pytest.raises(e.EnhancementError, match='conditional postponement'):
            run_summary(monkeypatch, 'el', case['segments'], lambda phase, req: result(**fields), calls)
    else:
        saved = run_summary(monkeypatch, 'el', case['segments'], lambda phase, req: result(**fields), calls)
    assert case == original and [x['phase'] for x in calls] == ['direct', 'unload']
    body = calls[0]['request']
    chunks = e._summary_source_chunks(case['segments'], source_language='el')
    assert body['messages'][1]['content'] == e._summary_excerpt(chunks[0])
    assert 'υπό όρο αναβολή: μέλλοντας' in body['messages'][0]['content']
    assert len(body['messages'][0]['content'].encode()) <= 1800
    assert body['options']['num_predict'] == 1024 and calls[0]['timeout_seconds'] == 240
    expected = deepcopy(fields['sentences'])
    if not bad:
        # The future-only counterfactual still drops the explicitly scoped
        # subject. Verify source-bound restoration without changing the model reply.
        expected[2] = expected[2].replace('η παράδοση θα αναβληθεί', 'η παράδοση των δύο ποδηλάτων θα αναβληθεί')
    hypothetical = {'summary': ' '.join(expected), 'key_points': expected,
                    'chapters': [{'start': case['segments'][0]['start'], 'title': fields['chapter_title']}]}
    assert evaluator.indexed_greek_projection_preserved(case, chunks, calls[:1], hypothetical) is (not bad)
    if not bad:
        assert saved == hypothetical


@pytest.mark.parametrize('source,output,rejected', [
    (SOURCE, BAD, True),
    (SOURCE, f'Αν {CONDITION}, η παράδοση των δύο ποδηλάτων αναβλήθηκε.', True),
    (SOURCE, f'Η προσφορά δεν πληρώθηκε και η παράδοση αναβλήθηκε εάν {CONDITION}.', True),
    (SOURCE, BAD.upper(), True),
    (SOURCE, f'Η παράδοση θα αναβληθεί αν {CONDITION}.', False),
    (SOURCE, f'Η παράδοση δεν αναβλήθηκε αν {CONDITION}.', False),
    (SOURCE, f'Η παράδοση αναβλήθηκε αν {CONDITION};', False),
    (SOURCE, f'Η συνάντηση αναβλήθηκε αν {CONDITION}.', False),
    (SOURCE, 'Η παράδοση αναβλήθηκε αν βρέθηκαν ελαττωματικά φρένα.', False),
    (SOURCE, f'«{BAD}»', False),
    (f'«Παράδειγμα. {SOURCE}»', BAD, False),
    (SOURCE + ' Η προηγούμενη παράδοση αναβλήθηκε.', BAD, False),
    (SOURCE.replace('θα αναβληθεί.', 'θα αναβληθεί;'), BAD, False),
    (SOURCE.replace('θα αναβληθεί', 'δεν θα αναβληθεί'), BAD, False),
    (SOURCE.replace('η παράδοση των δύο ποδηλάτων θα αναβληθεί', 'οι παραδόσεις θα αναβληθούν'),
     f'Οι παραδόσεις αναβλήθηκαν αν {CONDITION}.', True),
])
def test_explicit_same_condition_only(source, output, rejected):
    if rejected:
        with pytest.raises(e.EnhancementError, match='conditional postponement'):
            e._reject_greek_conditional_postponement(source, output)
    else:
        e._reject_greek_conditional_postponement(source, output)
    assert evaluator.observed_conditional_postponement_conflict(source, output) is rejected


# Actual f38afb3 QA run 48592275909, artifact 16430446039, workshop
# response content SHA256 42d84682a8948162a809d9c41b4536229471e297142722d0e5e948bca21bbf26.
# Full response was already rejected for aggregate length; the same false
# status must not pass merely because a future response is shorter.
OBSERVED_CLAUSE = ('Η προσφορά δεν έχει πληρωθεί, και αν ο προμηθευτής δεν επιβεβαιώσει '
                   'διαθεσιμότητα, η παράδοση των δύο ποδηλάτων αναβλήθηκε.')


@pytest.mark.parametrize('output,rejected', [
    (OBSERVED_CLAUSE, True),
    (BAD.replace('τη διαθεσιμότητα', 'διαθεσιμότητα'), True),
    (OBSERVED_CLAUSE.replace('αναβλήθηκε', 'θα αναβληθεί'), False),
    (OBSERVED_CLAUSE.replace('δεν επιβεβαιώσει', 'επιβεβαιώσει'), False),
    (OBSERVED_CLAUSE.replace('προμηθευτής', 'πελάτης'), False),
    (OBSERVED_CLAUSE.replace('διαθεσιμότητα', 'τιμή'), False),
    (OBSERVED_CLAUSE.replace('αναβλήθηκε', 'δεν αναβλήθηκε'), False),
    (OBSERVED_CLAUSE.replace('αναβλήθηκε.', 'αναβλήθηκε;'), False),
    ('«' + OBSERVED_CLAUSE + '»', False),
])
def test_observed_article_omission_and_conditional_order(output, rejected):
    if rejected:
        with pytest.raises(e.EnhancementError, match='conditional postponement'):
            e._reject_greek_conditional_postponement(SOURCE, output)
    else:
        e._reject_greek_conditional_postponement(SOURCE, output)
    assert evaluator.observed_conditional_postponement_conflict(SOURCE, output) is rejected


def test_shortened_actual_clause_cannot_pass_direct_admission(monkeypatch):
    # Counterfactual shorter output containing the unmodified observed clause.
    fields = {'sentences': [OBSERVED_CLAUSE], 'key_points': [1], 'chapter_title': 'Παράδοση'}
    events = []
    with pytest.raises(e.EnhancementError, match='conditional postponement'):
        run_summary(monkeypatch, 'el', CASE['segments'], lambda *_: result(**fields), events)
    assert [event['phase'] for event in events] == ['direct', 'unload']
    chunks = e._summary_source_chunks(CASE['segments'], source_language='el')
    hypothetical = {'summary': OBSERVED_CLAUSE, 'key_points': [OBSERVED_CLAUSE],
                    'chapters': [{'start': CASE['segments'][0]['start'], 'title': 'Παράδοση'}]}
    assert not evaluator.indexed_greek_projection_preserved(CASE, chunks, events[:1], hypothetical)


# Actual 8fa7f8b QA 48705995892, artifact 16484715934: sixth workshop
# sentence independently asserted a completed postponement, without its condition.
# Full response was rejected for length; this shorter hypothetical cannot pass.
OBSERVED_ASSERTION = ('Οι προσφορές δεν έχουν επιβεβαιωθεί, οπότε '
                      'η παράδοση των δύο ποδηλάτων αναβλήθηκε.')


@pytest.mark.parametrize('source,output,rejected', [
    (SOURCE, OBSERVED_ASSERTION, True),
    (SOURCE, 'Η παράδοση των δύο ποδηλάτων αναβλήθηκε.', True),
    (SOURCE, OBSERVED_ASSERTION.replace('αναβλήθηκε', 'θα αναβληθεί'), False),
    (SOURCE, OBSERVED_ASSERTION.replace('αναβλήθηκε', 'δεν αναβλήθηκε'), False),
    (SOURCE, OBSERVED_ASSERTION.replace('δύο ποδηλάτων', 'τριών ποδηλάτων'), False),
    (SOURCE, 'Η παράδοση αναβλήθηκε.', False),
    (SOURCE, 'Η παράδοση των δύο ποδηλάτων αναβλήθηκε;', False),
    (SOURCE, 'Ίσως οι προσφορές δεν επιβεβαιώθηκαν, οπότε η παράδοση των δύο ποδηλάτων αναβλήθηκε.', False),
    (SOURCE, 'Αν δεν επιβεβαιώθηκαν οι προσφορές, οπότε η παράδοση των δύο ποδηλάτων αναβλήθηκε.', False),
    (SOURCE, 'Δεν ισχύει ότι οι προσφορές δεν επιβεβαιώθηκαν, οπότε η παράδοση των δύο ποδηλάτων αναβλήθηκε.', False),
    (SOURCE, '«' + OBSERVED_ASSERTION + '»', False),
    (SOURCE + ' Η προηγούμενη παράδοση αναβλήθηκε.', OBSERVED_ASSERTION, False),
])
def test_condition_dropped_for_exact_qualified_subject(source, output, rejected):
    if rejected:
        with pytest.raises(e.EnhancementError, match='conditional postponement'):
            e._reject_greek_conditional_postponement(source, output)
    else:
        e._reject_greek_conditional_postponement(source, output)
    assert evaluator.observed_conditional_postponement_conflict(source, output) is rejected


def test_actual_assertion_cannot_pass_as_shorter_direct_summary(monkeypatch):
    fields = {'sentences': [OBSERVED_ASSERTION], 'key_points': [1], 'chapter_title': 'Παράδοση'}
    events = []
    with pytest.raises(e.EnhancementError, match='conditional postponement'):
        run_summary(monkeypatch, 'el', CASE['segments'], lambda *_: result(**fields), events)
    assert [event['phase'] for event in events] == ['direct', 'unload']
    chunks = e._summary_source_chunks(CASE['segments'], source_language='el')
    hypothetical = {'summary': OBSERVED_ASSERTION, 'key_points': [OBSERVED_ASSERTION],
                    'chapters': [{'start': CASE['segments'][0]['start'], 'title': 'Παράδοση'}]}
    assert not evaluator.indexed_greek_projection_preserved(CASE, chunks, events[:1], hypothetical)
