#!/usr/bin/env python3
"""Verify exact retained prefix and one changed final native request; no quality approval."""
import argparse
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import time
import zipfile

import enhancements as e
import evaluate_summary_quality as qa

ROOT = Path(__file__).resolve().parents[2]
ARTIFACT_SHA = 'a5cf6bc69f1d020b5ebc56b4840d36d84b2e5d2b0d3910c375a5c9fbb9817d6a'
CORPUS_SHA = '0b241fc12d8a86e4fab50ecb8a3371588c6e8bc67754c782fcc5ef996001c830'
TRIAL = 'LINKSCRIBE_EXPERIMENT_GREEK_INDEXED_SYNTHESIS'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load(path):
    if sha(path.read_bytes()) != ARTIFACT_SHA:
        raise ValueError('Artifact checksum mismatch')
    with zipfile.ZipFile(path) as archive:
        raw = archive.read('summary-evaluation.json')
    ledger = json.loads(raw)
    corpus = (ROOT / 'tests/fixtures/summary_quality_cases.json').read_bytes()
    case = next(c for c in json.loads(corpus)['cases'] if c['id'] == 'summary-long-el-photo-archive')
    captured = ledger['cases'][0]
    events = captured['requests']
    if (sha(corpus) != CORPUS_SHA or ledger['source_before'] != ledger['source_after']
            or captured['fixture'] != case or captured['structural_pass'] or len(events) != 32
            or events[30]['phase'] != 'synthesis' or events[30]['error']['type'] != 'TimeoutError'
            or events[31]['phase'] != 'unload' or captured['chunker_input'] != case['segments']):
        raise ValueError('Retained source/failure identity mismatch')
    for name in ('app.py', 'library.py', 'library_backup.py', 'batch_store.py', 'tests/evaluate_summary_quality.py'):
        if sha((ROOT / name).read_bytes()) != ledger['source_before']['sha256'][name]:
            raise ValueError('Unchanged source mismatch: ' + name)
    return ledger, case, captured


def projection(event):
    """Independent reference projection, then reuse the existing prose contract."""
    reply = event['response_json']
    if not event.get('response_evidence_available') or reply.get('done') is not True or reply.get('done_reason') == 'length':
        raise ValueError('Missing completed generation')
    fields = json.loads(reply['message']['content'])
    if not isinstance(fields, dict) or set(fields) != {'sentences', 'summary_ids', 'key_points'}:
        raise ValueError('Unexpected indexed fields')
    facts = fields['sentences']
    if not isinstance(facts, list) or not 1 <= len(facts) <= 12:
        raise ValueError('Invalid fact count')
    for key in ('summary_ids', 'key_points'):
        ids = fields[key]
        if (not isinstance(ids, list) or not 1 <= len(ids) <= 8
                or any(type(i) is not int or not 1 <= i <= len(facts) for i in ids)
                or len(set(ids)) != len(ids)):
            raise ValueError('Invalid indices')
    if set(fields['summary_ids'] + fields['key_points']) != set(range(1, len(facts) + 1)):
        raise ValueError('Unused sentence')
    if any(not isinstance(f, str) or not f.strip() for f in facts):
        raise ValueError('Invalid sentence')
    result = {'summary': ' '.join(facts[i-1].strip() for i in fields['summary_ids']),
              'key_points': [facts[i-1].strip() for i in fields['key_points']]}
    # The adapted view is solely for unchanged legacy chain/prose checks.
    view = deepcopy(event)
    view['request']['format'] = qa.expected_greek_compact_synthesis_schema()
    view['response_json']['message']['content'] = json.dumps(result, ensure_ascii=False)
    if not qa.compact_synthesis_contract(view) or not qa.summary_response_scripts_preserved(event):
        raise ValueError('Projected prose exceeds original contract')
    for fact in facts:
        single = deepcopy(view)
        single['response_json']['message']['content'] = json.dumps({'summary': fact, 'key_points': [fact]})
        if not qa.compact_synthesis_contract(single):
            raise ValueError('Invalid individual fact')
    return result, view


def run(ledger, case, captured, mode, report, save):
    old = mode == 'parent-replay'
    native = mode == 'native-tail'
    events = captured['requests']
    result = report[mode] = {'requests': [], 'verified': False}
    cursor = 0
    original = e.local_ollama_json
    if native:
        actual = qa.runtime_identity(e)
        expected = ledger['runtime_before']
        for field in ('configured_model', 'version', 'inference_options'):
            if actual[field] != expected[field]:
                raise ValueError('Runtime mismatch: ' + field)
        if actual['model']['digest'] != expected['model']['digest']:
            raise ValueError('Model digest mismatch')
        result['runtime'] = actual
    synthetic = {'sentences': ['Η ομάδα συζήτησε το πρόγραμμα.', 'Η δημοσίευση εκκρεμεί.'],
                 'summary_ids': [1, 2], 'key_points': [2]}

    def transport(path, request, *, timeout):
        nonlocal cursor
        if path != '/api/chat' or cursor >= len(events):
            raise AssertionError('Unexpected transport extension')
        prior = events[cursor]
        phase = qa.summary_request_phase(request, control=e.is_ollama_control_request(request))
        if phase != prior['phase'] or timeout != prior['timeout_seconds']:
            raise AssertionError(f'Phase/deadline mismatch at {cursor}')
        if old or cursor != 30:
            if request != prior['request']:
                raise AssertionError(f'Exact request mismatch at {cursor}')
        else:
            check = deepcopy(request)
            check['format'] = prior['request']['format']
            check['messages'][0] = prior['request']['messages'][0]
            if (check != prior['request'] or request['format'] == prior['request']['format']
                    or request['messages'][0] == prior['request']['messages'][0]
                    or 'summary_ids' not in request['format']['properties']):
                raise AssertionError('Only final task schema and system may change')
        index = cursor
        cursor += 1
        if index < 30 or old or (index == 31 and not native):
            result['requests'].append({**deepcopy(prior), 'origin': 'retained-native-replay'})
            if 'error' in prior:
                raise TimeoutError(prior['error']['message'])
            return deepcopy(prior['response_json'])
        event = {'kind': prior['kind'], 'phase': phase, 'request': deepcopy(request),
                 'timeout_seconds': timeout, 'origin': 'fresh-native' if native else 'synthetic-counterfactual'}
        start = time.monotonic()
        try:
            reply = original(path, request, timeout=timeout) if native else {
                'done': True, 'done_reason': 'stop', 'message': {'content': json.dumps(synthetic, ensure_ascii=False)}}
            event['response_json'] = qa.safe_response(reply)
            event['response_evidence_available'] = True
            return reply
        except Exception as exc:
            event['error'] = {'type': type(exc).__name__, 'message': str(exc)}
            raise
        finally:
            event['elapsed_seconds'] = round(time.monotonic() - start, 3)
            result['requests'].append(event)
            save()

    segments = deepcopy(case['segments'])
    chunks = e._summary_source_chunks(segments, source_language='el')
    if chunks != captured['source_chunks']:
        raise AssertionError('Source chunk identity changed')
    previous = os.environ.get(TRIAL)
    if old:
        os.environ.pop(TRIAL, None)
    else:
        os.environ[TRIAL] = '1'
    e.local_ollama_json = transport
    try:
        output = e.summarize_segments(segments, 'el')
        result['output'] = output
        if old or cursor != 32:
            raise AssertionError('Unexpected replay completion')
        projected, view = projection(result['requests'][30])
        adapted = deepcopy(result['requests'])
        adapted[30] = view
        # Do not present this adapted view as a native ledger. Original events stay intact.
        effective = qa.effective_summary_requests(case, adapted, chunks)
        checks = {'exact_prefix_and_final_unload': cursor == 32,
                  'source_coverage': qa.source_requests_preserve_source(case, chunks, adapted),
                  'unchanged_note_chain': qa.synthesis_inputs_preserved(chunks, effective),
                  'source_appendices': qa.greek_closing_source_projection_preserved(case, chunks, effective, output),
                  'key_points_exact': output['key_points'] == projected['key_points'],
                  'chapter_starts': [x['start'] for x in output['chapters']] == list(dict.fromkeys(c[0]['start'] for c in chunks)),
                  'source_unmodified': segments == case['segments']}
        result['checks'] = checks
        result['verified'] = all(checks.values())
    except e.EnhancementError as exc:
        result['error'] = str(exc)
        result['verified'] = old and cursor == 32 and captured['job']['warnings'] == ['Summary: ' + str(exc)]
        if not old:
            raise
    finally:
        e.local_ollama_json = original
        if previous is None:
            os.environ.pop(TRIAL, None)
        else:
            os.environ[TRIAL] = previous
        save()
    if not result['verified']:
        raise AssertionError(mode + ' verification failed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifact', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--native', action='store_true')
    args = parser.parse_args()
    os.environ['LINKSCRIBE_OLLAMA_MODEL'] = 'qwen3:4b'
    os.environ['LINKSCRIBE_OLLAMA_THREADS'] = '4'
    os.environ.pop('LINKSCRIBE_OLLAMA_RETAIN_MODELS', None)
    files = [Path(__file__), ROOT / 'enhancements.py', ROOT / 'tests/evaluate_summary_quality.py']
    identities = lambda: {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in files}
    report = {'artifact': 16658668166, 'semantic_quality': 'unreviewed', 'source_before': identities(), 'passed': False}
    save = lambda: qa.checkpoint(args.output, report)
    try:
        ledger, case, captured = load(args.artifact)
        for mode in ('parent-replay', 'synthetic-tail') + (('native-tail',) if args.native else ()):
            run(ledger, case, captured, mode, report, save)
        report['passed'] = True
    except Exception as exc:
        report['error'] = f'{type(exc).__name__}: {exc}'
    finally:
        report['source_after'] = identities()
        report['passed'] = report['passed'] and report['source_before'] == report['source_after']
        save()
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
