"""One native permission recovery, after seven exact recorded replies.

A successful structural screen is not complete translation or semantic approval.
"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
from unittest.mock import patch

import enhancements as ai
from evaluate_translation_quality import (DEFAULT_CORPUS, atomic_checkpoint,
    observe_requests, runtime_identity, source_identity)

FIXTURES = Path(__file__).parent / 'fixtures'
PREFIX = json.loads((FIXTURES / 'permission_retry_365cdc4.json').read_text(encoding='utf-8'))['observed'][:7]
CAPTURE = json.loads((FIXTURES / 'permission_retry_f97676a.json').read_text(encoding='utf-8'))
CASE = next(c for c in json.loads(DEFAULT_CORPUS.read_text(encoding='utf-8'))['cases']
            if c['id'] == 'long-en-el-community-archive')
MODEL_DIGEST = '359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7'


def digest(value, *, ascii=True):
    return hashlib.sha256(json.dumps(value, ensure_ascii=ascii, sort_keys=True,
                                     separators=(',', ':')).encode()).hexdigest()


def verify_request(body):
    old = deepcopy(body)
    wire = old['messages'][1]['content']
    expected = CASE['segments'][0]['text'].split('\n\n')[-2]
    if wire != expected:
        raise ValueError('Raw source paragraph differs from captured source')
    parts, separators = ai._complete_declarative_parts(wire, 'en')
    if len(parts) != 4 or parts[0] + ''.join(s + p for s, p in zip(separators, parts[1:])) != wire:
        raise ValueError('Source sentence frame differs')
    suffix = (f" Το μήνυμα χρήστη περιέχει ακριβώς {len(parts)} προτάσεις του πρωτοτύπου, όχι JSON. "
              "Μετάφρασε κάθε πρόταση σε ένα στοιχείο του πίνακα translations, με την ίδια σειρά. "
              "Return only the Greek translations, not the source sentences, identifiers or arrows.")
    if not old['messages'][0]['content'].endswith(suffix):
        raise ValueError('Raw sentence protocol missing')
    old['messages'][0]['content'] = old['messages'][0]['content'][:-len(suffix)]
    old['messages'][1]['content'] = ('Translate each text into Greek. Keep all content, never summarize. JSON input: '
                                     + ai._translation_json(parts))
    if digest(old) != CAPTURE['request_sha256']:
        raise ValueError('Native request differs beyond the documented input protocol')


class RecoveryAccepted(Exception):
    pass


def run_probe(report, checkpoint):
    source = deepcopy(CASE['segments'])
    before = deepcopy(source)
    native = ai._ollama
    calls = 0
    report.update(requests=[], semantic_quality='unreviewed', status='incomplete', replayed_prefix=0)

    def reply(payload):
        nonlocal calls
        calls += 1
        if calls <= len(PREFIX):
            captured = PREFIX[calls - 1]
            if digest({'messages': payload['messages'], 'schema': payload['response_schema']}, ascii=False) != captured['request_sha256']:
                raise ValueError('Replay prefix request differs')
            report['replayed_prefix'] = calls
            return deepcopy(captured['reply'])
        if calls == len(PREFIX) + 1:
            return native(payload)
        raise RecoveryAccepted()

    with observe_requests(report['requests'], checkpoint):
        transport = ai.local_ollama_json

        def checked_transport(path, payload=None, timeout=1.5):
            if path == '/api/chat' and not ai.is_ollama_control_request(payload):
                verify_request(payload)
                if timeout != 240:
                    raise ValueError('Native timeout differs')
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
    report['source_unchanged'] = source == before
    report['inference_requests'] = sum(q['kind'] == 'inference' for q in report['requests'])
    report['cleanup_confirmed'] = any(q['kind'] == 'control' and
        json.loads(q.get('response_json', '{}')).get('done_reason') == 'unload'
        and json.loads(q.get('response_json', '{}')).get('done') is True for q in report['requests'])
    checkpoint()
    return (report['status'] == 'recovery_accepted' and report['source_unchanged']
            and calls == 9 and report['replayed_prefix'] == 7
            and report['inference_requests'] == 1 and report['cleanup_confirmed'])


def main(output):
    output = Path(output)
    report = {'runtime': runtime_identity(), 'source': source_identity(DEFAULT_CORPUS),
              'probe_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'capture_sha256': hashlib.sha256((FIXTURES / 'permission_retry_f97676a.json').read_bytes()).hexdigest()}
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
