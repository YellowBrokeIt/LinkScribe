"""One native late permission recovery with exact captured transport prefix."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
from unittest.mock import patch

import enhancements as ai
from evaluate_translation_quality import (DEFAULT_CORPUS, atomic_checkpoint,
    observe_requests, runtime_identity, source_identity)

CAPTURE_SHA = '85b8105aa8452522efcb7a54889f386e99af2c09fd5802b32e6febe7c72cc683'
PARENT = '6d05a999326e0f8853d86f8304adc3c2e786990f'
MODEL = '359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7'
HINT = ('Κάθε στοιχείο μόνο η ελληνική μετάφραση, χωρίς το αγγλικό πρωτότυπο, '
        'id, text ή βέλη αντιστοίχισης. ')
NOTICE_HINT = (
    'Not go unnoticed means that an existing problem will be noticed or detected '
    '(να μην περάσει απαρατήρητο / να εντοπιστεί), not that the problem will be prevented. '
    'Keep the detection purpose and its subject. ')
READ_HINT = (
    'For a person who reads something again, preserve the active reading action and its tense '
    '(διαβάζω / ξαναδιαβάζω), not a passive verb. ')
PREFIX = "[0-9 ,.'’«(–—-]*"
OLD_PREFIX = r'(?:[^"\\Α-Ωα-ωΆΈΉΊΌΎΏάέήίόύώϊϋΐΰΪΫ.\r\n…][.]?)*'


class RecoveryAccepted(Exception):
    pass


def load_capture(path):
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != CAPTURE_SHA:
        raise ValueError('Captured evaluation identity changed')
    evaluation = json.loads(raw)
    if evaluation['source']['git_commit'] != PARENT:
        raise ValueError('Captured parent changed')
    case = next(c for c in evaluation['cases'] if c['id'] == 'long-en-el-community-archive')
    fixture = next(c for c in json.loads(DEFAULT_CORPUS.read_text(encoding='utf-8'))['cases']
                   if c['id'] == case['id'])
    if case['segments'] != fixture['segments'] or len(case['requests']) != 12:
        raise ValueError('Source or event inventory changed')
    return case


def verify_request(payload, original):
    prior = deepcopy(payload)
    message = prior['messages'][0]
    spec = prior['format']['properties']['translations']['items']
    if message['content'].count(HINT) != 1 or spec['pattern'].count(PREFIX) != 1:
        raise ValueError('Expected exactly one new hint and grammar prefix')
    for hint in (NOTICE_HINT, READ_HINT):
        if message['content'].count(hint) != 1:
            raise ValueError('Expected exactly one contextual meaning hint')
        message['content'] = message['content'].replace(hint, '')
    message['content'] = message['content'].replace(HINT, '')
    spec['pattern'] = spec['pattern'].replace(PREFIX, OLD_PREFIX)
    if prior != original:
        raise ValueError('Candidate differs from the exact captured request beyond the intended hints and grammar prefix')


def run_probe(case, report, checkpoint):
    source = deepcopy(case['segments'])
    snapshot = deepcopy(source)
    events = case['requests']
    replayed = 0
    attempted = False
    report.update(requests=[], semantic_quality='unreviewed', status='incomplete',
                  capture_sha256=CAPTURE_SHA, captured_parent=PARENT)
    with observe_requests(report['requests'], checkpoint):
        native = ai.local_ollama_json

        def replay(path, payload=None, timeout=1.5):
            nonlocal replayed, attempted
            if path != '/api/chat':
                raise ValueError('Unexpected pipeline path')
            if replayed < 10:
                event = events[replayed]
                if payload != event['request'] or timeout != event['timeout_seconds']:
                    raise ValueError(f'Prefix transport mismatch at event {replayed}')
                replayed += 1
                return json.loads(event['response_json'])
            if ai.is_ollama_control_request(payload):
                return native(path, payload, timeout=timeout)
            if attempted:
                raise RecoveryAccepted()
            verify_request(payload, events[10]['request'])
            if timeout != events[10]['timeout_seconds']:
                raise ValueError('Target timeout changed')
            attempted = True
            return native(path, payload, timeout=timeout)

        try:
            with patch.object(ai, 'local_ollama_json', replay):
                ai.translate_segments(source, 'el', 'en')
        except RecoveryAccepted:
            report['status'] = 'recovery_accepted'
        except Exception as exc:
            report['status'] = 'recovery_rejected'
            report['error'] = {'type': type(exc).__name__, 'message': str(exc)}
    report['prefix_events_replayed'] = replayed
    report['source_unchanged'] = source == snapshot
    report['inference_requests'] = sum(q['kind'] == 'inference' for q in report['requests'])
    report['cleanup_confirmed'] = any(q['kind'] == 'control' and
        json.loads(q.get('response_json', '{}')).get('done_reason') == 'unload'
        and json.loads(q.get('response_json', '{}')).get('done') is True for q in report['requests'])
    checkpoint()
    return (report['status'] == 'recovery_accepted' and replayed == 10
            and report['source_unchanged'] and report['inference_requests'] == 1
            and report['cleanup_confirmed'])


def main(capture, output):
    case = load_capture(capture)
    output = Path(output)
    report = {'runtime': runtime_identity(), 'source': source_identity(DEFAULT_CORPUS),
              'probe_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    checkpoint = lambda: atomic_checkpoint(output, report)
    checkpoint()
    if (report['runtime']['ollama_version'] != '0.40.12' or
            report['runtime']['model']['digest'] != MODEL):
        raise ValueError('Native runtime or model differs from captured trial')
    passed = run_probe(case, report, checkpoint)
    print(json.dumps({k: v for k, v in report.items() if k != 'requests'}, ensure_ascii=False))
    return int(not passed)


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:]))
