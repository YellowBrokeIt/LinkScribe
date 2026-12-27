"""Captured 4fd493d Greek workshop response, not fresh model inference."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

import enhancements as e
import evaluate_summary_quality as qa
import pytest
from test_greek_summary_length_recovery import run_summary, result

CASE = next(c for c in json.loads((Path(__file__).parent / 'fixtures/summary_quality_cases.json').read_text(encoding='utf-8'))['cases']
            if c['id'] == 'summary-el-workshop-counts')
ACTUAL = {
    'sentences': [
        'Η Χριστίνα οργανώνει εργαστήριο επισκευής ποδηλάτων με εξέταση φρένων από τον Πέτρο και κατάλογο συμμετεχόντων από την Ευγενία.',
        'Μέχρι το τέλος της δοκιμής ελεγχθηκαν έξι ποδήλατα, από τα οποία τέσσερα ήταν έτοιμα για χρήση.',
        'Τα δύο άλλα ποδήλατα χρειάζονται νέα καλώδια, ενώ η παραγγελία ανταλλακτικών δεν έχει σταλεί λόγω αναμονής της τελικής προσφοράς.',
        'Η προσφορά €39.60 για όλα τα καλώδια δεν έχει πληρωθεί, και η παράδοση αναβαλλόταν αν ο προμηθευτής δεν επιβεβαιώσει τη διαθεσιμότητα.',
        'Η Ευγενία θα ενημερώσει τους ιδιοκτήτες μόνο μετά τον ολοκληρωμένο έλεγχο του Πέτρου, ενώ τα τέσσερα έτοιμα ποδήλατα θα παραληφθούν.',
    ],
    'key_points': [1, 2, 3, 4, 5],
    'chapter_title': 'Εργαστήριο Ποδηλάτων: Επισκευή και Παράδοση',
}
CONDITION = 'ο προμηθευτής δεν επιβεβαιώσει τη διαθεσιμότητα'
SOURCE = f'Αν {CONDITION}, η παράδοση των δύο ποδηλάτων θα αναβληθεί.'
BAD = f'Η παράδοση αναβαλλόταν αν {CONDITION}.'


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def test_captured_reply_rejected_by_direct_pipeline_and_independent_qa(monkeypatch):
    source = deepcopy(CASE['segments'])
    original = deepcopy(source)
    assert digest(ACTUAL) == '35d3fc262d49f3ea345d7ae340e3dd82ac8131db21489cb30b7500d86972a764'
    assert digest(source) == 'ed08db30af1053c315a8c3cf1ed1b8ff4e1c152bc8122f19aaf93f77ae4140a7'
    raw = json.dumps(ACTUAL, ensure_ascii=False, indent=2)
    assert hashlib.sha256(raw.encode()).hexdigest() == '22f14d28ca7c1c371fa321c835dd31c6b35705763bdc196db4e4970b353efaeb'
    calls = []
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', 'qwen3:4b')
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_THREADS', '4')
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_SUMMARY_MODEL', raising=False)
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_RETAIN_MODELS', raising=False)

    def transport(path, request, *, timeout):
        assert path == '/api/chat'
        control = e.is_ollama_control_request(request)
        phase = qa.summary_request_phase(request, control=control)
        if control:
            assert request == {'model': 'qwen3:4b', 'messages': [], 'stream': False, 'keep_alive': 0}
            assert timeout == 5
            reply = {'done': True, 'done_reason': 'unload'}
        else:
            assert digest(request) == '06b48ace65658e028205715b610101da6d86f2ecf5511e1c25edad3674daa0cc'
            assert timeout == 240
            reply = {'done': True, 'done_reason': 'stop', 'message': {'content': raw}}
        calls.append({'kind': 'control' if control else 'inference', 'phase': phase,
                      'request': deepcopy(request), 'timeout_seconds': timeout,
                      'response_json': deepcopy(reply), 'response_evidence_available': True})
        return reply

    monkeypatch.setattr(e, 'local_ollama_json', transport)
    with pytest.raises(e.EnhancementError, match='conditional postponement'):
        e.summarize_segments(source, 'el')
    assert source == original and [x['phase'] for x in calls] == ['direct', 'unload']
    # The independent QA must not accept the historically persisted, otherwise
    # structurally valid projection, including the existing financial repair.
    chunks = e._summary_source_chunks(source, source_language='el')
    turns = [part['text'] for part in chunks[0]]
    sentences = e._restore_greek_financial_total_scope(turns, ACTUAL['sentences'])
    saved = {'summary': ' '.join(sentences), 'key_points': sentences,
             'chapters': [{'start': source[0]['start'], 'title': ACTUAL['chapter_title']}]}
    assert len(saved['summary']) == 650 <= len(' '.join(t['text'] for t in source)) * 3 // 4 == 654
    assert not qa.indexed_greek_projection_preserved(CASE, chunks, calls[:1], saved)


@pytest.mark.parametrize('source,output,rejected', [
    (SOURCE, BAD, True),
    (SOURCE, f'Αν {CONDITION}, η παράδοση των δύο ποδηλάτων αναβαλλόταν.', True),
    (SOURCE, f'Η προσφορά δεν πληρώθηκε και η παράδοση αναβαλλόταν εάν {CONDITION}.', True),
    (SOURCE, BAD.replace('τη διαθεσιμότητα', 'διαθεσιμότητα'), True),
    (SOURCE, BAD.upper(), True),
    (SOURCE, BAD.replace('αναβαλλόταν', 'θα αναβληθεί'), False),
    (SOURCE, BAD.replace('αναβαλλόταν', 'δεν αναβαλλόταν'), False),
    (SOURCE, BAD[:-1] + ';', False),
    (SOURCE, BAD.replace('παράδοση', 'συνάντηση'), False),
    (SOURCE, BAD.replace('δεν επιβεβαιώσει', 'επιβεβαιώσει'), False),
    (SOURCE, BAD.replace('προμηθευτής', 'πελάτης'), False),
    (SOURCE, BAD.replace('διαθεσιμότητα', 'τιμή'), False),
    (SOURCE, 'Η παράδοση αναβαλλόταν.', False),
    (SOURCE, f'«{BAD}»', False),
    (f'«Παράδειγμα. {SOURCE}»', BAD, False),
    (SOURCE + ' Η προηγούμενη παράδοση αναβαλλόταν.', BAD, False),
    (SOURCE + ' Οι προηγούμενες παραδόσεις αναβάλλονταν.', BAD, False),
    (SOURCE.replace('θα αναβληθεί.', 'θα αναβληθεί;'), BAD, False),
    (SOURCE.replace('θα αναβληθεί', 'δεν θα αναβληθεί'), BAD, False),
    (SOURCE.replace('η παράδοση των δύο ποδηλάτων θα αναβληθεί', 'οι παραδόσεις θα αναβληθούν'),
     f'Οι παραδόσεις αναβάλλονταν αν {CONDITION}.', True),
])
def test_only_explicit_same_condition(source, output, rejected):
    if rejected:
        with pytest.raises(e.EnhancementError, match='conditional postponement'):
            e._reject_greek_conditional_postponement(source, output)
    else:
        e._reject_greek_conditional_postponement(source, output)
    assert qa.observed_conditional_postponement_conflict(source, output) is rejected


def test_compact_future_scope_still_saves(monkeypatch):
    source = deepcopy(CASE['segments'])
    calls = []
    sentences = ['Έξι ποδήλατα ελέγχθηκαν, τέσσερα είναι έτοιμα.',
                 f'Η παράδοση θα αναβληθεί αν {CONDITION}.']
    saved = run_summary(monkeypatch, 'el', source, lambda *_: result(
        sentences=sentences, key_points=[1, 2], chapter_title='Επισκευή ποδηλάτων'), calls)
    assert saved['key_points'][1] == f'Η παράδοση των δύο ποδηλάτων θα αναβληθεί αν {CONDITION}.'
    chunks = e._summary_source_chunks(source, source_language='el')
    assert qa.indexed_greek_projection_preserved(CASE, chunks, calls[:1], saved)
