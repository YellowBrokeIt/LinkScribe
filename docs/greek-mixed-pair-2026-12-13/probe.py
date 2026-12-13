#!/usr/bin/env python3
"""Exact failed native ledger replay; only the changed downstream requests are fresh."""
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
ARTIFACT_SHA = 'eefc5c7bf5fac57a7f03dd90963e581933d2b154039350c11358e27a235019f7'
CORPUS_SHA = '0b241fc12d8a86e4fab50ecb8a3371588c6e8bc67754c782fcc5ef996001c830'
PAIR = '[speaker="Speaker 1"] Ο Ευθύμης ανέλαβε την καταγραφή των αρχείων και τον έλεγχο των διπλοτύπων. Βρήκε 24 επιπλέον αντίγραφα εικόνων που υπήρχαν ήδη στη συλλογή, οπότε οι διαφορετικές φωτογραφίες ήταν 72.'
SYNTHETIC = ['[speaker="Speaker 1"] Ελληνικές λεζάντες· ξένη επιγραφή: εξήγηση μόνο μετά έλεγχο.', 'Ευανάγνωστα μακριά.']


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def response(**fields):
    return {'done': True, 'done_reason': 'stop', 'message': {'content': json.dumps(fields, ensure_ascii=False)}}


def load(path):
    if sha(path.read_bytes()) != ARTIFACT_SHA:
        raise ValueError('Native artifact checksum mismatch.')
    with zipfile.ZipFile(path) as archive:
        ledger = json.loads(archive.read('native-tail.json'))
    corpus = (ROOT / 'tests/fixtures/summary_quality_cases.json').read_bytes()
    if sha(corpus) != CORPUS_SHA or ledger['passed'] or ledger['source_before'] != ledger['source_after']:
        raise ValueError('Source or failure identity mismatch.')
    capture = ledger['native-tail']['requests']
    if len(capture) != 38 or capture[36]['phase'] != 'reduce' or capture[37]['phase'] != 'unload':
        raise ValueError('Unexpected capture boundary.')
    bad = json.loads(capture[36]['response_json']['message']['content'])['notes']
    if len(bad[1]) != 100 or not bad[1].endswith('αφούε.'):
        raise ValueError('Expected cap-clipped native fact missing.')
    case = next(item for item in json.loads(corpus)['cases'] if item['id'] == 'summary-long-el-photo-archive')
    return ledger, case


def run(ledger, case, mode, report, save):
    old = mode == 'parent-replay'
    native = mode == 'native-tail'
    capture = ledger['native-tail']['requests']
    prefix = 38 if old else 36
    result = report[mode] = {'requests': [], 'verified': False}
    cursor = 0
    original = e.local_ollama_json
    runtime = ledger['native-tail']['runtime']
    if native:
        actual = qa.runtime_identity(e)
        for field in ('configured_model', 'version', 'inference_options'):
            if actual[field] != runtime[field]:
                raise ValueError('Runtime mismatch: ' + field)
        if actual['model']['digest'] != runtime['model']['digest']:
            raise ValueError('Model digest mismatch.')
        result['runtime'] = actual
    fresh = []
    seen = set()
    source_text = capture[36]['request']['messages'][-1]['content']
    projected = None

    def transport(path, request, *, timeout):
        nonlocal cursor, projected
        if path != '/api/chat':
            raise AssertionError('Unexpected path.')
        control = e.is_ollama_control_request(request)
        phase = qa.summary_request_phase(request, control=control)
        if cursor < prefix:
            event = capture[cursor]
            if (request, phase, timeout) != (event['request'], event['phase'], event['timeout_seconds']):
                raise AssertionError(f'Exact capture mismatch at {cursor}.')
            cursor += 1
            result['requests'].append({**deepcopy(event), 'origin': 'retained-native-replay'})
            return deepcopy(event['response_json'])
        if old:
            raise AssertionError('Unexpected parent extension.')
        if not control:
            text = request['messages'][-1]['content']
            if phase not in {'reduce', 'synthesis'} or len(text.encode()) > 3200:
                raise AssertionError('Unbounded or unexpected request.')
            if request['options'] != {**runtime['inference_options'], 'num_predict': 384 if phase == 'reduce' else 2048}:
                raise AssertionError('Changed inference budget.')
            key = json.dumps(request, ensure_ascii=False, sort_keys=True)
            if key in seen:
                raise AssertionError('Repeated identical request.')
            seen.add(key)
            fresh.append(phase)
            if len(fresh) == 1:
                prior = capture[36]['request']
                if phase != 'reduce' or text != source_text or request['format'] != prior['format'] or request['messages'][0] == prior['messages'][0]:
                    raise AssertionError('Expected changed prompt, unchanged pair and grammar.')
            elif fresh != ['reduce', 'synthesis'] or projected is None:
                raise AssertionError('Unexpected downstream inference.')
            else:
                if text.count('\n\n'.join(projected)) != 1 or text.count(PAIR) != 1 or 'αφούε.' in text:
                    raise AssertionError('Pair attribution boundary or source contrast lost.')
                # Independently reconstruct the whole synthesis from the known
                # successful counterfactual prior synthesis, replacing only its pair.
                reference = next(x['request']['messages'][-1]['content'] for x in ledger['synthetic-tail']['requests'] if x['phase'] == 'synthesis')
                previous = 'Εξήγηση μόνο μετά τον έλεγχο. Ζητήθηκε ευανάγνωστο υλικό.'
                if reference.count(previous) != 1 or text != reference.replace(previous, '\n\n'.join(projected)):
                    raise AssertionError('Unexpected synthesis changes outside the pair.')
                result['synthesis_bytes'] = len(text.encode())
        event = {'kind': 'control' if control else 'inference', 'phase': phase, 'request': deepcopy(request),
                 'timeout_seconds': timeout, 'origin': 'fresh-native' if native else 'synthetic-counterfactual'}
        start = time.monotonic()
        try:
            reply = original(path, request, timeout=timeout) if native else (
                {'done': True, 'done_reason': 'unload'} if control else response(notes=SYNTHETIC) if phase == 'reduce' else
                response(summary='Συνθετική δοκιμή.', key_points=['Όχι αξιολόγηση μοντέλου.']))
            event['response_json'] = qa.safe_response(reply)
            if phase == 'reduce':
                facts = json.loads(reply['message']['content'])['notes']
                # Independent projection: exact known label, no label on the second note.
                label = '[speaker="Speaker 1"] '
                if len(facts) == 2 and facts[0].startswith(label) and not facts[1].startswith('[speaker='):
                    projected = ['[Speaker 1] ' + facts[0][len(label):], facts[1]]
            return reply
        except Exception as exc:
            event['error'] = f'{type(exc).__name__}: {exc}'
            raise
        finally:
            event['elapsed_seconds'] = round(time.monotonic() - start, 3)
            result['requests'].append(event)
            save()

    segments = deepcopy(case['segments'])
    flags = (e._SUMMARY_DUPLICATE_COUNT_TRIAL, e._SUMMARY_SEPARATED_TURN_FIRST_TRIAL, e._SUMMARY_MIXED_PAIR_TRIAL)
    tokens = [flag.set(value) for flag, value in zip(flags, (True, True, not old))]
    e.local_ollama_json = transport
    try:
        result['output'] = e.summarize_segments(segments, 'el')
        result['verified'] = not old and cursor == prefix and fresh == ['reduce', 'synthesis'] and result['requests'][-1]['phase'] == 'unload'
    except e.EnhancementError as exc:
        result['error'] = f'{type(exc).__name__}: {exc}'
        result['verified'] = old and cursor == prefix and result['error'] == ledger['error']
        if not old:
            raise
    finally:
        for flag, token in zip(flags, tokens):
            flag.reset(token)
        e.local_ollama_json = original
        if segments != case['segments']:
            raise AssertionError('Source mutated.')
        save()
    if not result['verified']:
        raise AssertionError('Replay verification failed.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifact', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--native', action='store_true')
    args = parser.parse_args()
    os.environ['LINKSCRIBE_OLLAMA_MODEL'] = 'qwen3:4b'
    os.environ['LINKSCRIBE_OLLAMA_THREADS'] = '4'
    os.environ.pop('LINKSCRIBE_OLLAMA_RETAIN_MODELS', None)
    files = [Path(__file__), ROOT / 'enhancements.py', ROOT / 'tests/evaluate_summary_quality.py', ROOT / 'tests/fixtures/summary_quality_cases.json']
    identities = lambda: {str(path.relative_to(ROOT)): sha(path.read_bytes()) for path in files}
    report = {'artifact': 16652255363, 'semantic_quality': 'unreviewed', 'source_before': identities(), 'passed': False}
    save = lambda: qa.checkpoint(args.output, report)
    try:
        ledger, case = load(args.artifact)
        for mode in ('parent-replay', 'synthetic-tail') + (('native-tail',) if args.native else ()):
            run(ledger, case, mode, report, save)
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
