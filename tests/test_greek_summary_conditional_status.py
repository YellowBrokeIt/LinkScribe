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
    hypothetical = {'summary': ' '.join(fields['sentences']), 'key_points': fields['sentences'],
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
