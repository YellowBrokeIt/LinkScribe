#!/usr/bin/env python3
"""One native synthesis trial using the actual failed final request, not the whole corpus."""
from copy import deepcopy
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
from unittest.mock import patch

import enhancements as e
from evaluate_summary_quality import checkpoint, runtime_identity, safe_response

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / 'tests/fixtures/greek_indexed_synthesis_2026_12_15.txt'
PARENT = '6245dd9ea5948d2954124afa22486cd8956d13f4'
ARTIFACT = 16901727231
LEDGER_SHA = '3a6d1b6b3c2c8c9eb39a9b2d38d6036e13c59e53acd8078b3ef9177b0572c9e7'
REQUEST_SHA = 'b9c4f82fd7cea3bc3de196725e991aac09109c6a5eecd4f1a36806a5985d9351'
MODEL_DIGEST = '359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7'
OPTIONS = {'temperature': 0, 'num_ctx': 8192, 'num_predict': 2048, 'num_thread': 4}
OLD_TASK = 'γράψε στο summary τι συνέβη και τι αποφασίστηκε (στόχος 35–45 λέξεις) και στο key_points έως 8 βασικά σημεία (8–14 λέξεις το καθένα).'
NEW_TASK = ('γράψε στο key_points έως 8 βασικά σημεία (8–14 λέξεις το καθένα). '
            'Στο summary μόνο διαφορετικοί δείκτες από το 1, σε σειρά ανάγνωσης, '
            'για σύνοψη 35–45 λέξεων: τι συνέβη και τι αποφασίστηκε.')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return sha(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode())


def requests():
    raw = LEDGER.read_bytes()
    if sha(raw) != LEDGER_SHA or not 0 < len(raw) <= 3200:
        raise ValueError('The actual failed synthesis input changed.')
    system = e._greek_synthesis_prompt(has_closing_source=False, has_speakers=True, compact=True)
    old = {'model': 'qwen3:4b', 'stream': False,
           'messages': [{'role': 'system', 'content': system}, {'role': 'user', 'content': raw.decode('utf-8')}],
           'options': OPTIONS.copy(), 'format': e._greek_compact_synthesis_schema(), 'think': False}
    if canonical(old) != REQUEST_SHA or system.count(OLD_TASK) != 1:
        raise ValueError('The parent request contract no longer matches the captured request.')
    new = deepcopy(old)
    new['messages'][0]['content'] = system.replace(OLD_TASK, NEW_TASK)
    new['format']['properties'] = {
        'key_points': old['format']['properties']['key_points'],
        'summary': {'type': 'array', 'minItems': 1, 'maxItems': 8,
                    'items': {'type': 'integer', 'minimum': 1, 'maximum': 8}},
    }
    new['format']['required'] = ['key_points', 'summary']
    return old, new


def project(fields, source):
    error = 'Invalid indexed compact synthesis.'
    if not isinstance(fields, dict) or set(fields) != {'summary', 'key_points'}:
        raise e.EnhancementError(error)
    points, indices = fields['key_points'], fields['summary']
    if (not isinstance(points, list) or not 1 <= len(points) <= 8
            or any(not isinstance(point, str) or point != point.strip() for point in points)
            or not isinstance(indices, list) or not 1 <= len(indices) <= len(points)
            or any(type(i) is not int or not 1 <= i <= len(points) for i in indices)
            or len(set(indices)) != len(indices)):
        raise e.EnhancementError(error)
    if any(e._DEPENDENT_SUMMARY_POINT.match(point) for point in points):
        raise e.EnhancementError(error)
    response = {'summary': ' '.join(points[i - 1] for i in indices), 'key_points': points}
    e._check_summary_scripts(source, response)
    e._validate_greek_compact_synthesis(response)
    return e._summary_result(response, [])


def invoke(body):
    if e.ollama_inference_options() != OPTIONS or e.ollama_settings()[1] != body['model']:
        raise ValueError('Native inference options differ from the captured parent.')
    with e._ollama_phase('summary'):
        return e._summary_call(body['messages'][0]['content'], body['messages'][1]['content'],
                               response_schema=body['format'])


def self_test():
    old, new = requests()
    assert old['messages'][1] == new['messages'][1]
    assert old['options'] == new['options']
    fields = {'summary': [2, 1], 'key_points': ['Η δημόσια επιλογή είναι 54 εικόνες.', 'Για 12 εικόνες εκκρεμεί απάντηση.']}
    expected = 'Για 12 εικόνες εκκρεμεί απάντηση. Η δημόσια επιλογή είναι 54 εικόνες.'
    calls = []

    def transport(path, payload, *, timeout):
        calls.append((path, deepcopy(payload), timeout))
        if e.is_ollama_control_request(payload):
            return {'done': True, 'done_reason': 'unload'}
        if payload == old:
            raise TimeoutError('Captured parent deadline expired.')
        assert payload == new and timeout == 240
        return {'done': True, 'done_reason': 'stop', 'message': {'content': json.dumps(fields, ensure_ascii=False)}}

    with patch.dict('os.environ', {'LINKSCRIBE_OLLAMA_MODEL': 'qwen3:4b', 'LINKSCRIBE_OLLAMA_THREADS': '4', 'LINKSCRIBE_OLLAMA_RETAIN_MODELS': '0'}), patch.object(e, 'local_ollama_json', transport):
        try:
            invoke(old)
        except e.EnhancementError as exc:
            assert '240 seconds' in str(exc)
        else:
            raise AssertionError('The captured failure was not reproduced.')
        output = project(invoke(new), new['messages'][1]['content'])
    assert output == {'summary': expected, 'key_points': fields['key_points'], 'chapters': []}
    assert len(calls) == 4 and calls[0] == ('/api/chat', old, 240) and calls[2] == ('/api/chat', new, 240)
    assert all(e.is_ollama_control_request(calls[i][1]) for i in (1, 3))
    invalid = [None, {}, {**fields, 'extra': 1}, {**fields, 'summary': []},
               {**fields, 'summary': [True]}, {**fields, 'summary': [1, 1]},
               {**fields, 'summary': [0]}, {**fields, 'summary': [3]},
               {**fields, 'summary': ['1']}, {**fields, 'key_points': [' Ατελής.']},
               {'summary': [1], 'key_points': ['Ατελής πρόταση']},
               {'summary': [1], 'key_points': ['α' * 158 + '.']},
               {'summary': [1], 'key_points': ['Από τα οποία εγκρίθηκαν.']},
               {'summary': [1], 'key_points': ['Αρχείο.', 'Αρχείο.']},
               {'summary': [1], 'key_points': ['Σύντομη πραγματολογική σύνοψη.']},
               {'summary': [1, 2, 3], 'key_points': [c * 145 + '.' for c in 'αβγ']},
               {'summary': [1], 'key_points': ['照片.']}]
    for value in invalid:
        try:
            project(value, new['messages'][1]['content'])
        except e.EnhancementError:
            continue
        raise AssertionError(f'Admitted invalid response: {value!r}')
    print(f'Exact captured parent timeout replay, candidate transport/projection and {len(invalid)} rejection controls passed.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return 0
    if args.output is None:
        parser.error('--output is required for native execution')
    paths = (Path(__file__), ROOT / 'enhancements.py', LEDGER)
    before = {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in paths}
    report = {'parent': PARENT, 'artifact_id': ARTIFACT, 'ledger_sha256': LEDGER_SHA,
              'source_before': before, 'semantic_quality': 'unreviewed', 'complete': False,
              'requests': [], 'structural_pass': False}
    checkpoint(args.output, report)
    transport = e.local_ollama_json

    def capture(path, payload=None, *, timeout=10):
        event = {'path': path, 'request': deepcopy(payload), 'timeout': timeout}
        started = time.monotonic()
        try:
            result = transport(path, payload, timeout=timeout)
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
        if (report['runtime']['model']['digest'] != MODEL_DIGEST
                or report['runtime']['configured_model'] != 'qwen3:4b'
                or report['runtime']['version'].get('version') != '0.40.12'):
            raise ValueError('Model or runtime differs from the actual captured parent.')
        old, new = requests()
        report['parent_request_sha256'] = canonical(old)
        report['trial_request_sha256'] = canonical(new)
        e.local_ollama_json = capture
        report['result'] = project(invoke(new), new['messages'][1]['content'])
        events = report['requests']
        if (len(events) != 2 or events[0]['request'] != new or events[0]['timeout'] != 240
                or not e.is_ollama_control_request(events[1]['request'])
                or events[1].get('response', {}).get('done_reason') != 'unload'):
            raise ValueError('Unexpected trial transport or unconfirmed model cleanup.')
        report['structural_pass'] = True
    except Exception as exc:
        report['error'] = f'{type(exc).__name__}: {exc}'
    finally:
        e.local_ollama_json = transport
        report['source_after'] = {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in paths}
        report['complete'] = True
        if report['source_after'] != before:
            report['structural_pass'] = False
            report['error'] = 'Source changed during trial.'
        checkpoint(args.output, report)
    print(json.dumps({k: report.get(k) for k in ('structural_pass', 'error', 'semantic_quality')}))
    return 0 if report['structural_pass'] else 1


if __name__ == '__main__':
    sys.exit(main())
