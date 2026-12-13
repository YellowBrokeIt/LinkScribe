#!/usr/bin/env python3
"""Reproduce the failed native reduction and replay only the changed tail."""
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
ARTIFACT_SHA = 'cd94ba1730ea9d0ec25c465405c9205b8852ebf889c5d1c1c6958511c4e5dbc5'
CORPUS_SHA = '0b241fc12d8a86e4fab50ecb8a3371588c6e8bc67754c782fcc5ef996001c830'
PREFIX = 34
PAIR = ('[speaker="Speaker 1"] Ο Ευθύμης ανέλαβε την καταγραφή των αρχείων και τον έλεγχο των διπλοτύπων. '
        'Βρήκε 24 επιπλέον αντίγραφα εικόνων που υπήρχαν ήδη στη συλλογή, οπότε οι διαφορετικές φωτογραφίες ήταν 72.')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load_capture(path):
    if sha(path.read_bytes()) != ARTIFACT_SHA:
        raise ValueError('Retained native artifact differs.')
    with zipfile.ZipFile(path) as archive:
        ledger = json.loads(archive.read('native-tail.json'))
    corpus = (ROOT / 'tests/fixtures/summary_quality_cases.json').read_bytes()
    if (sha(corpus) != CORPUS_SHA or ledger['source_before'] != ledger['source_after']
            or ledger['parent'] != 'd85ad8447bf75e2f82bb5702fe2443f0a8459668'
            or ledger['passed'] or ledger['error'] != 'EnhancementError: Ollama did not return complete compact summary reduction facts.'):
        raise ValueError('Retained source or failure differs.')
    case = next(item for item in json.loads(corpus)['cases'] if item['id'] == 'summary-long-el-photo-archive')
    events = ledger['native-tail']['requests']
    if (len(events) != 36 or events[PREFIX]['phase'] != 'reduce'
            or events[PREFIX+1]['phase'] != 'unload'
            or len(ledger['parent-full-replay']['requests']) != 33):
        raise ValueError('Unexpected replay boundary.')
    return ledger, case


def response(**fields):
    return {'done': True, 'done_reason': 'stop', 'message': {'content': json.dumps(fields, ensure_ascii=False)}}


def run(ledger, case, mode, report, save):
    parent = mode == 'parent-replay'
    old = mode == 'failed-trial-replay'
    native = mode == 'native-tail'
    capture = ledger['parent-full-replay' if parent else 'native-tail']['requests']
    prefix = len(capture) if parent or old else PREFIX
    result = report[mode] = {'requests': [], 'verified': False}
    events = result['requests']
    cursor = 0
    original = e.local_ollama_json
    runtime = ledger['native-tail']['runtime']
    if native:
        actual = qa.runtime_identity(e)
        if (actual['configured_model'] != runtime['configured_model']
                or actual['model']['digest'] != runtime['model']['digest']
                or actual['version'] != runtime['version']
                or actual['inference_options'] != runtime['inference_options']):
            raise ValueError('Native runtime differs.')
        result['runtime'] = actual
    fresh = 0
    seen = set()
    omitted = capture[PREFIX]['request']['messages'][-1]['content'] if not parent else ''
    turn, _, neighbor = omitted.partition('\n\n')

    def transport(path, request, *, timeout):
        nonlocal cursor, fresh
        control = e.is_ollama_control_request(request)
        phase = qa.summary_request_phase(request, control=control)
        if path != '/api/chat':
            raise ValueError('Unexpected transport path.')
        if cursor < prefix:
            event = capture[cursor]
            if (request, phase, timeout) != (event['request'], event['phase'], event['timeout_seconds']):
                raise AssertionError(f'Exact capture mismatch at event {cursor}.')
            cursor += 1
            events.append({**deepcopy(event), 'origin': 'retained-native-replay'})
            return deepcopy(event['response_json'])
        if parent or old:
            raise AssertionError('Unexpected replay extension.')
        if phase not in {'reduce', 'synthesis', 'unload'}:
            raise AssertionError('Map calls may not be repeated.')
        if not control:
            fresh += 1
            text = request['messages'][-1]['content']
            if (len(text.encode()) > 3200 or request['options'] != {**runtime['inference_options'],
                    'num_predict': 384 if phase == 'reduce' else 2048}):
                raise AssertionError('Changed inference limits.')
            key = json.dumps(request, ensure_ascii=False, sort_keys=True)
            if key in seen:
                raise AssertionError('Repeated identical fresh request.')
            seen.add(key)
            if fresh == 1:
                if (phase != 'reduce' or text != turn or not neighbor
                        or request['format'] != qa.expected_separated_turn_schema(turn)):
                    raise AssertionError('Expected independently bound isolated source turn.')
            if not native and fresh == 2 and neighbor not in text:
                raise AssertionError('Unchanged neighboring note lost before next inference.')
        event = {'kind': 'control' if control else 'inference', 'phase': phase,
                 'request': deepcopy(request), 'timeout_seconds': timeout,
                 'origin': 'fresh-native' if native else 'synthetic-counterfactual'}
        start = time.monotonic()
        try:
            if native:
                reply = original(path, request, timeout=timeout)
            elif control:
                reply = {'done': True, 'done_reason': 'unload'}
            elif fresh == 1:
                options = request['format']['properties']['notes']['enum']
                reply = response(notes=next(x for x in options if 'μόνο αφού ελεγχόταν η ανάγνωση.' in x and not x.startswith('[speaker="Speaker 1"] Οι βασικές')))
            elif phase == 'reduce' and fresh == 2:
                reply = response(notes=['Εξήγηση μόνο μετά τον έλεγχο.', 'Ζητήθηκε ευανάγνωστο υλικό.'])
            elif phase == 'synthesis' and fresh == 3:
                reply = response(summary='Συζητήθηκαν τα κριτήρια για την έκθεση.', key_points=['Εκκρεμεί έλεγχος.'])
            else:
                raise AssertionError('Unexpected synthetic continuation.')
            event['response_json'] = qa.safe_response(reply)
            event['response_evidence_available'] = True
            return reply
        except Exception as exc:
            event['error'] = f'{type(exc).__name__}: {exc}'
            raise
        finally:
            event['elapsed_seconds'] = round(time.monotonic() - start, 3)
            events.append(event)
            save()

    segments = deepcopy(case['segments'])
    tokens = (e._SUMMARY_DUPLICATE_COUNT_TRIAL.set(not parent), e._SUMMARY_SEPARATED_TURN_FIRST_TRIAL.set(not (parent or old)))
    e.local_ollama_json = transport
    try:
        output = e.summarize_segments(segments, 'el')
        result['output'] = output
        if old:
            raise AssertionError('Previous failed response unexpectedly accepted.')
        if parent:
            result['verified'] = cursor == prefix and output == ledger['parent-full-replay']['output']
        else:
            chunks = e._summary_source_chunks(segments, source_language='el')
            effective = qa.effective_summary_requests(case, events, chunks)
            synthesis = [event for event in events if event['phase'] == 'synthesis']
            result['checks'] = {
                'exact_prefix': cursor == prefix,
                'source_requests': qa.source_requests_preserve_source(case, chunks, events),
                'independent_synthesis_accounting': qa.synthesis_inputs_preserved(chunks, effective, duplicate_count_trial=True, separated_turn_first_trial=True),
                'exact_count_in_synthesis': len(synthesis) == 1 and synthesis[0]['request']['messages'][-1]['content'].count(PAIR) == 1,
                'chapter_starts': [chapter['start'] for chapter in output['chapters']] == [group[0]['start'] for group in chunks],
                'final_unload': events[-1].get('response_json', {}).get('done_reason') == 'unload',
                'origin': all(event['origin'] == ('fresh-native' if native else 'synthetic-counterfactual') for event in events[prefix:]),
            }
            if not native and effective is not None:
                changed = deepcopy(effective)
                next_request = next(item for item in changed if item['phase'] == 'reduce' and item['request']['messages'][-1]['content'] == turn)
                next_request['request']['messages'][-1]['content'] = omitted
                result['checks']['reject_mixed_request'] = not qa.synthesis_inputs_preserved(chunks, changed, duplicate_count_trial=True, separated_turn_first_trial=True)
                changed = deepcopy(effective)
                next_request = next(item for item in changed if item['phase'] == 'reduce' and neighbor in item['request']['messages'][-1]['content'] and item['request']['messages'][-1]['content'] != omitted and 'μόνο αφού' in item['request']['messages'][-1]['content'])
                next_request['request']['messages'][-1]['content'] = next_request['request']['messages'][-1]['content'].replace('\n\n' + neighbor, '')
                result['checks']['reject_missing_neighbor'] = not qa.synthesis_inputs_preserved(chunks, changed, duplicate_count_trial=True, separated_turn_first_trial=True)
                result['checks']['reject_wrong_scheduler'] = not qa.synthesis_inputs_preserved(chunks, effective, duplicate_count_trial=True)
            result['verified'] = all(result['checks'].values())
    except e.EnhancementError as exc:
        result['error'] = f'{type(exc).__name__}: {exc}'
        if old:
            result['verified'] = cursor == prefix and result['error'] == ledger['error']
        else:
            raise
    finally:
        e._SUMMARY_DUPLICATE_COUNT_TRIAL.reset(tokens[0])
        e._SUMMARY_SEPARATED_TURN_FIRST_TRIAL.reset(tokens[1])
        e.local_ollama_json = original
        if segments != case['segments']:
            raise AssertionError('Source mutated.')
        save()
    return result['verified']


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
    report = {'artifact': 16649318193, 'semantic_quality': 'unreviewed', 'source_before': identities(), 'complete': False, 'passed': False}
    save = lambda: qa.checkpoint(args.output, report)
    save()
    try:
        ledger, case = load_capture(args.artifact)
        for mode in ('parent-replay', 'failed-trial-replay', 'synthetic-tail') + (('native-tail',) if args.native else ()):
            if not run(ledger, case, mode, report, save):
                raise AssertionError(f'{mode} failed independent checks.')
        report['passed'] = True
    except Exception as exc:
        report['error'] = f'{type(exc).__name__}: {exc}'
    finally:
        report['source_after'] = identities()
        report['passed'] = report['passed'] and report['source_before'] == report['source_after']
        report['complete'] = True
        save()
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
