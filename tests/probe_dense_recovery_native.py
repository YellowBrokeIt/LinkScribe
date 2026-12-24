"""One actual recovery request, forced by the retained bad first response.

This is NOT a complete translation or a semantic evaluation. No reference
answer is injected into native inference. The initial reply is a replay.
"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
from unittest.mock import patch

import enhancements as ai
from evaluate_translation_quality import atomic_checkpoint, observe_requests, runtime_identity
from evaluate_translation_quality import DEFAULT_CORPUS, source_identity

CASE = next(case for case in json.loads(DEFAULT_CORPUS.read_text(encoding='utf-8'))['cases']
            if case['id'] == 'long-en-el-community-archive')

ACTUAL = 'Στην αρχή της συνάντησης του κοινωνικού αρχείου, Μαρία έλεγε 17 ηχογραφήσεις. Μόνο 3 ομιλητές έχαθε συναίνεση για δημόσια διαθέσιμο; τα άλλα καταγραφήματα ήταν ακόμα προσωπικά. Εγράφει τον αριθμό 42 σε ένα κόκκινο ετικέτα για να ταυτοποιηθεί η συστοιχία, όχι για να απαριθμήσει τις ηχογραφήσε: Η ομάδα συμφωνήθηκε ότι η σιωπή ενός άτομου δεν πρέπει να θεωρείται ως άδεια για δημόσια διαθέσιμο.'
PARENT_REQUEST_SHA = '3a17b6fb28cd6b619bdc948a23715b496b8bc05974d04186ce911802ed8a843e'
MODEL_DIGEST = '359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7'


class RecoveryAccepted(Exception):
    """The pipeline reached its next paragraph after validating recovery."""


def verify_request(body):
    prior = deepcopy(body)
    hint = ("A physical storage box is κουτί αποθήκευσης or κιβώτιο αποθήκευσης. "
            "Keep the container distinct from its contents and any label. ")
    if prior['messages'][0]['content'].count(hint) != 1:
        raise ValueError('Expected exactly one storage box guidance block')
    prior['messages'][0]['content'] = prior['messages'][0]['content'].replace(hint, '')
    count_hint = ("Counting objects means μέτρησε or καταμέτρησε, not έλεγε or είπε. "
                  "Keep the counted quantity attached to the counted objects. ")
    if prior['messages'][0]['content'].count(count_hint) != 1:
        raise ValueError('Expected exactly one counting guidance block')
    prior['messages'][0]['content'] = prior['messages'][0]['content'].replace(count_hint, '')
    spec = prior['format']['properties']['translations']['items']
    exclusion = r'[^"\\'
    if spec['pattern'].count(exclusion) != 3:
        raise ValueError('Expected exactly three delimiter-safe classes')
    spec['pattern'] = spec['pattern'].replace(exclusion, '[^')
    digest = hashlib.sha256(json.dumps(prior, sort_keys=True, ensure_ascii=True,
                                       separators=(',', ':')).encode()).hexdigest()
    if digest != PARENT_REQUEST_SHA:
        raise ValueError('Native recovery differs from captured request beyond delimiter classes, storage box and counting guidance')


def run_probe(report, checkpoint):
    source = deepcopy(CASE['segments'])
    snapshot = deepcopy(source)
    native = ai._ollama
    calls = 0
    report['requests'] = []
    report['semantic_quality'] = 'unreviewed'
    report['initial_reply_replayed'] = True
    report['status'] = 'incomplete'

    def reply(payload):
        nonlocal calls
        calls += 1
        if calls == 1:
            return {'translations': [ACTUAL]}
        if calls == 2:
            return native(payload)
        raise RecoveryAccepted()

    with observe_requests(report['requests'], checkpoint):
        transport = ai.local_ollama_json

        def checked_transport(path, payload=None, timeout=1.5):
            if path == '/api/chat' and not ai.is_ollama_control_request(payload):
                verify_request(payload)
            return transport(path, payload, timeout=timeout)

        try:
            with patch.object(ai, '_ollama', reply), patch.object(ai, 'local_ollama_json', checked_transport):
                ai.translate_segments(source, 'el', 'en')
        except RecoveryAccepted:
            report['status'] = 'recovery_accepted'
        except Exception as exc:
            report['status'] = 'recovery_rejected'
            report['error'] = {'type': type(exc).__name__, 'message': str(exc)}
    report['pipeline_calls'] = calls
    report['source_unchanged'] = source == snapshot
    report['inference_requests'] = sum(q['kind'] == 'inference' for q in report['requests'])
    report['cleanup_confirmed'] = any(q['kind'] == 'control' and
        json.loads(q.get('response_json', '{}')).get('done_reason') == 'unload'
        and json.loads(q.get('response_json', '{}')).get('done') is True for q in report['requests'])
    checkpoint()
    return (report['status'] == 'recovery_accepted' and report['source_unchanged']
            and calls == 3 and report['inference_requests'] == 1 and report['cleanup_confirmed'])


def main(output):
    output = Path(output)
    report = {'runtime': runtime_identity(), 'source': source_identity(DEFAULT_CORPUS),
              'probe_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    checkpoint = lambda: atomic_checkpoint(output, report)
    checkpoint()
    if (report['runtime']['ollama_version'] != '0.40.12' or
            report['runtime']['model']['digest'] != MODEL_DIGEST):
        raise ValueError('Native runtime or model differs from captured trial')
    passed = run_probe(report, checkpoint)
    print(json.dumps({k: v for k, v in report.items() if k != 'requests'}, ensure_ascii=True))
    return int(not passed)


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1]))
