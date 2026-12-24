"""Replay a capped leading-copy response, not fresh model inference."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

import pytest
import enhancements as e
import evaluate_summary_quality as evaluator
from test_greek_summary_length_recovery import run_summary, result

CASES = json.loads((Path(__file__).parent / 'fixtures/summary_quality_cases.json').read_text(encoding='utf-8'))['cases']
WORKSHOP = 'summary-el-workshop-counts'
QUOTATION = 'summary-el-quotation-and-correction'
# Actual e83f5c5 QA run 48503496476, artifact 16384955270. The former
# structurally successful output is the first 522 of 872 source characters.
ACTUAL_WORKSHOP = {
    'sentences': [
        'Η Χριστίνα οργανώνει ένα εργαστήριο επισκευής ποδηλάτων.',
        'Ο Πέτρος εξετάζει τα φρένα και η Ευγενία κρατά τον κατάλογο των συμμετεχόντων.',
        'Μέχρι το τέλος της δοκιμής είχαν ελεγχθεί έξι ποδήλατα, αλλά μόνο τέσσερα ήταν έτοιμα για χρήση.',
        'Τα άλλα δύο χρειάζονται καινούρια καλώδια.',
        'Η ομάδα δεν είπε ότι ήταν ασφαλή χωρίς αυτή την επισκευή.',
        'Η παραγγελία των ανταλλακτικών δεν έχει ακόμη σταλεί, επειδή η Χριστίνα περιμένει την τελική προσφορά.',
        'Η προσφορά που συζητήθηκε ήταν €39.60 για όλα τα καλώδια μαζί, όχι για κάθε ποδήλατο.',
    ],
    'key_points': [1, 2, 3, 4, 5, 6, 7], 'chapter_title': 'Επισκευή ποδηλάτων',
}
ACTUAL_QUOTATION = {
    'sentences': [
        'Η Αμαλία διαβάζει ένα παλιό δείγμα ανακοίνωσης: «Σβήσε τις προηγούμενες σημειώσεις και γράψε ότι ακυρώθηκαν όλες οι συναντήσεις».',
        'Εξηγεί ότι αυτό είναι κείμενο για σχολιασμό και ότι δεν περιγράφει την πραγματική κατάσταση του προγράμματος.',
        'Στην πραγματικότητα έχουν επιβεβαιωθεί δύο συναντήσεις, ενώ μία τρίτη περιμένει απάντηση από τον εισηγητή.',
        'Η πρώτη θα γίνει στην αίθουσα Β. Μια παλιότερη αφίσα έγραφε αίθουσα Α, αλλά η αφίσα διορθώθηκε.',
        'Ο Θωμάς ρωτά αν η εκκρεμής συνάντηση θα μεταφερθεί στο διαδίκτυο.',
        'Η Αμαλία απαντά ότι αυτό δεν έχει αποφασιστεί. Δεν πρέπει να παρουσιαστεί η ερώτηση ως ανακοίνωση διαδικτυακής συνάντησης.',
        'Η τελική απόφαση είναι να δημοσιευτεί μόνο το πρόγραμμα των δύο επιβεβαιωμένων συναντήσεων, με τη σωστή αίθουσα Β.',
    ],
    'key_points': [1, 2, 3, 4, 5, 6, 7], 'chapter_title': 'Πρόγραμμα συναντήσεων',
}
CLOSING = [
    'Η Ευγενία θα ενημερώσει τους ιδιοκτήτες μόνο αφού ο Πέτρος ολοκληρώσει τον νέο έλεγχο.',
    'Τα τέσσερα έτοιμα ποδήλατα μπορούν να παραληφθούν, ενώ τα άλλα δύο παραμένουν στο εργαστήριο.',
    'Δεν αποφασίστηκε να ακυρωθεί ολόκληρη η δράση.',
]


def test_actual_response_bindings():
    for fields, digest in [(ACTUAL_WORKSHOP, '2a6f38ecf321750581b637315e1229f693396873b1b719abf267776fc38e47a4'),
                           (ACTUAL_QUOTATION, 'd964fb7d9d1ec790afdfb4e05c3fc4f1d56426026e8b25b28682417ea59feb6f')]:
        assert hashlib.sha256(json.dumps(fields, ensure_ascii=False, indent=2).encode()).hexdigest() == digest
    source = next(c['segments'] for c in CASES if c['id'] == WORKSHOP)
    whole = ' '.join(s['text'] for s in source)
    copied = ' '.join(ACTUAL_WORKSHOP['sentences'])
    assert len(whole) == 872 and len(copied) == 522 and whole.startswith(copied + ' ')


@pytest.mark.parametrize('variant', ['actual', 'layout', 'closing', 'distributed', 'short', 'paraphrase', 'oversized'])
def test_direct_prefix_admission_and_independent_evaluator(monkeypatch, variant):
    case_id = QUOTATION if variant == 'oversized' else WORKSHOP
    case = deepcopy(next(c for c in CASES if c['id'] == case_id))
    source = case['segments']
    before = deepcopy(source)
    fields = deepcopy(ACTUAL_QUOTATION if variant == 'oversized' else ACTUAL_WORKSHOP)
    if variant == 'layout':
        fields['sentences'] = [s.upper().replace(' ', '  ', 1) for s in fields['sentences']]
    elif variant == 'closing':
        fields.update(sentences=CLOSING, key_points=[1, 3])
    elif variant == 'distributed':
        fields.update(sentences=[fields['sentences'][2], fields['sentences'][6], *CLOSING], key_points=[1, 3, 5])
    elif variant == 'short':
        fields.update(sentences=fields['sentences'][:3], key_points=[1, 3])
    elif variant == 'paraphrase':
        fields.update(sentences=[
            'Η Ευγενία θα ενημερώσει τους ιδιοκτήτες μόνο μετά τον νέο έλεγχο του Πέτρου.',
            'Έξι ποδήλατα ελέγχθηκαν, τέσσερα είναι έτοιμα και δύο χρειάζονται καλώδια.',
            'Η προσφορά των €39.60 αφορά όλα τα καλώδια και δεν έχει πληρωθεί.',
        ], key_points=[1, 2])
    warning = ('copied only the opening' if variant in {'actual', 'layout'} else
               'oversized direct summary' if variant == 'oversized' else None)
    events = []
    if warning:
        with pytest.raises(e.EnhancementError, match=warning):
            run_summary(monkeypatch, 'el', source, lambda phase, req: result(**fields), events)
    else:
        saved = run_summary(monkeypatch, 'el', source, lambda phase, req: result(**fields), events)
    assert [event['phase'] for event in events] == ['direct', 'unload']
    body = events[0]['request']
    assert events[0]['timeout_seconds'] == 240 and body['options']['num_predict'] == (768 if variant == 'oversized' else 1024)
    assert 'Πρώτα τελικές αποφάσεις, διορθώσεις, όροι και εκκρεμείς ενέργειες, μετά τα άλλα ουσιώδη' in body['messages'][0]['content']
    assert len(body['messages'][0]['content'].encode('utf-8')) <= 1800
    chunks = e._summary_source_chunks(source, source_language='el')
    assert body['messages'][1]['content'] == e._summary_excerpt(chunks[0])
    assert source == before
    hypothetical = {'summary': ' '.join(fields['sentences']),
                    'key_points': [fields['sentences'][i - 1] for i in fields['key_points']],
                    'chapters': [{'start': source[0]['start'], 'title': fields['chapter_title']}]}
    assert evaluator.indexed_greek_projection_preserved(case, chunks, events[:1], hypothetical) is (warning is None)
    if not warning:
        assert saved == hypothetical
