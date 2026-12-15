#!/usr/bin/env python3
"""Isolated single-field Greek synthesis: rank once, project a bounded overview."""
import argparse
from copy import deepcopy
import hashlib
import json
import re
from pathlib import Path
import time
from unittest.mock import patch

import enhancements as e
from evaluate_summary_quality import checkpoint, runtime_identity, safe_response

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / 'tests/fixtures/greek_indexed_synthesis_2026_12_15.txt'
LEDGER_SHA = '3a6d1b6b3c2c8c9eb39a9b2d38d6036e13c59e53acd8078b3ef9177b0572c9e7'
OPTIONS = {'temperature': 0, 'num_ctx': 8192, 'num_predict': 2048, 'num_thread': 4}
MODEL = 'qwen3:4b'
DIGEST = '359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7'


def request():
    raw = LEDGER.read_bytes()
    if hashlib.sha256(raw).hexdigest() != LEDGER_SHA:
        raise ValueError('Captured input changed.')
    base = e._greek_synthesis_prompt(has_closing_source=False, has_speakers=True, compact=True)
    tail = base[base.index('Αυτοτελείς ολοκληρωμένες προτάσεις'):]
    system = ('Με βάση όλες τις χρονολογικές σημειώσεις, γράψε στο facts έως 8 βασικά σημεία '
              '(8–14 λέξεις το καθένα, έως 160 χαρακτήρες). Βάλε πρώτα τις ουσιώδεις τελικές '
              'αποφάσεις, περιορισμούς και εκκρεμότητες: οι πρώτες 3–4 προτάσεις θα αποτελούν '
              'τη σύνοψη. Κάθε πρόταση να τελειώνει με τελεία. ' + tail)
    schema = {'type': 'object', 'properties': {'facts': {'type': 'array', 'minItems': 1,
              'maxItems': 8, 'items': {'type': 'string', 'minLength': 2, 'maxLength': 160}}},
              'required': ['facts'], 'additionalProperties': False}
    return {'model': MODEL, 'stream': False, 'messages': [{'role': 'system', 'content': system},
            {'role': 'user', 'content': raw.decode()}], 'options': OPTIONS.copy(),
            'format': schema, 'think': False}


def project(fields, source):
    error = 'Invalid ranked compact synthesis.'
    if not isinstance(fields, dict) or set(fields) != {'facts'}:
        raise e.EnhancementError(error)
    points = fields['facts']
    if (not isinstance(points, list) or not 1 <= len(points) <= 8
            or any(not isinstance(p, str) or p != p.strip() or not re.search(r"[α-ωΑ-ΩάέήίόύώϊϋΐΰΆΈΉΊΌΎΏ]", p)
                   or e._DEPENDENT_SUMMARY_POINT.match(p)
                   for p in points)):
        raise e.EnhancementError(error)
    candidates = [' '.join(points[:n]) for n in range(1, len(points) + 1)]
    candidates = [s for s in candidates if 35 <= len(s.split()) <= 45 and len(s) < 419]
    if not candidates:
        raise e.EnhancementError('No complete ranked overview meets the word and character budget.')
    summary = min(candidates, key=lambda s: abs(len(s.split()) - 40))
    response = {'summary': summary, 'key_points': points}
    e._check_summary_scripts(source, response)
    e._validate_greek_compact_synthesis(response)
    result = e._summary_result(response, [])
    if result['key_points'] != points:
        raise e.EnhancementError('Ranked projection changed a key point.')
    return result


def invoke(body):
    if e.ollama_inference_options() != OPTIONS or e.ollama_settings()[1] != MODEL:
        raise ValueError('Native options differ from the captured parent.')
    with e._ollama_phase('summary'):
        fields = e._summary_call(body['messages'][0]['content'], body['messages'][1]['content'],
                                 response_schema=body['format'])
    return project(fields, body['messages'][1]['content'])


def self_test():
    body = request()
    source = body['messages'][1]['content']
    points = ['Η δημόσια παρουσίαση εγκρίθηκε μόνο για 54 από τις 72 διαφορετικές φωτογραφίες.',
              'Για έξι φωτογραφίες υπήρχε άρνηση και για δώδεκα εκκρεμούσε ακόμη απάντηση.',
              'Η αίθουσα ανάγνωσης επιβεβαιώθηκε για τις 3 Νοεμβρίου στις 17:30.',
              'Το ανώτατο όριο των €215 παρέμεινε αμετάβλητο και δεν αναφέρθηκε πληρωμή.',
              'Η αρχική προσφορά των €128.40 δεν είχε γίνει ακόμη δεκτή.']
    fields = {'facts': points}
    calls = []
    def transport(path, payload, *, timeout):
        calls.append((path, deepcopy(payload), timeout))
        if e.is_ollama_control_request(payload):
            return {'done': True, 'done_reason': 'unload'}
        assert payload == body and timeout == 240
        return {'done': True, 'done_reason': 'stop', 'message': {'content': json.dumps(fields, ensure_ascii=False)}}
    with patch.dict('os.environ', {'LINKSCRIBE_OLLAMA_MODEL': MODEL, 'LINKSCRIBE_OLLAMA_THREADS': '4',
                                   'LINKSCRIBE_OLLAMA_RETAIN_MODELS': '0'}), patch.object(e, 'local_ollama_json', transport):
        result = invoke(body)
    assert result['key_points'] == points and result['summary'] == ' '.join(points[:4])
    assert len(calls) == 2 and e.is_ollama_control_request(calls[1][1])
    invalid = [None, {}, {'key_points': points, 'summary': [1]}, {**fields, 'extra': 1},
               {'facts': []}, {'facts': points * 2}, {'facts': [True]}, {'facts': points[:1]},
               {'facts': [' ' + points[0]] + points[1:]}, {'facts': points[:4] + [points[0]]},
               {'facts': points[:4] + ['Ατελής πρόταση']}, {'facts': points[:4] + ['α' * 159 + '.']},
               {'facts': points[:4] + ['Από τα οποία εγκρίθηκαν.']},
               {'facts': points[:4] + ['照片.']}, {'facts': points[:4] + ['string.']}]
    for value in invalid:
        try:
            project(value, source)
        except e.EnhancementError:
            continue
        raise AssertionError(f'Admitted invalid response: {value!r}')
    print(f'Ranked transport and projection passed; {len(invalid)} rejection controls passed.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--self-test', action='store_true')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return 0
    if args.output is None:
        parser.error('--output is required')
    paths = (Path(__file__), ROOT / 'enhancements.py', LEDGER)
    identity = lambda: {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    report = {'source_before': identity(), 'ledger_sha256': LEDGER_SHA, 'complete': False,
              'semantic_quality': 'unreviewed', 'structural_pass': False, 'requests': []}
    checkpoint(args.output, report)
    original = e.local_ollama_json
    def capture(path, payload=None, *, timeout=10):
        event = {'path': path, 'request': deepcopy(payload), 'timeout': timeout}
        started = time.monotonic()
        try:
            result = original(path, payload, timeout=timeout)
            event['response'] = safe_response(result)
            return result
        except Exception as exc:
            event['error'] = f'{type(exc).__name__}: {exc}'
            raise
        finally:
            event['elapsed_seconds'] = round(time.monotonic() - started, 3)
            report['requests'].append(event)
            checkpoint(args.output, report)
    try:
        report['runtime'] = runtime_identity(e)
        if (report['runtime']['model']['digest'] != DIGEST or report['runtime']['configured_model'] != MODEL
                or report['runtime']['version'].get('version') != '0.40.12'):
            raise ValueError('Native model/runtime differs from captured parent.')
        body = request()
        e.local_ollama_json = capture
        report['result'] = invoke(body)
        events = report['requests']
        if (len(events) != 2 or events[0]['request'] != body or events[0]['timeout'] != 240
                or not e.is_ollama_control_request(events[1]['request'])
                or events[1].get('response', {}).get('done_reason') != 'unload'):
            raise ValueError('Unexpected trial transport or unconfirmed cleanup.')
        report['structural_pass'] = True
    except Exception as exc:
        report['error'] = f'{type(exc).__name__}: {exc}'
    finally:
        e.local_ollama_json = original
        report['source_after'] = identity()
        report['complete'] = True
        if report['source_before'] != report['source_after']:
            report['structural_pass'] = False
            report['error'] = 'Source changed during trial.'
        checkpoint(args.output, report)
    print(json.dumps({k: report.get(k) for k in ('structural_pass', 'error', 'semantic_quality')}))
    return 0 if report['structural_pass'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
