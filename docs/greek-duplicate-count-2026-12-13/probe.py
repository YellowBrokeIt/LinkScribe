#!/usr/bin/env python3
"""Replay exact native maps; optionally run only the changed downstream stages."""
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
PARENT = 'd85ad8447bf75e2f82bb5702fe2443f0a8459668'
ARTIFACT_SHA = '639cd8b4a1cfa0e3b851da2af8e3b54e792aaabe1626be92a65f1b68a9ac5a85'
LEDGER_SHA = 'c1ad3cafe4af19485ec94bce677cca2d24644a5e6acf92842a9ffa7f22069115'
CORPUS_SHA = '0b241fc12d8a86e4fab50ecb8a3371588c6e8bc67754c782fcc5ef996001c830'
PAIR = ('[speaker="Speaker 1"] Ο Ευθύμης ανέλαβε την καταγραφή των αρχείων και τον έλεγχο των διπλοτύπων. '
        'Βρήκε 24 επιπλέον αντίγραφα εικόνων που υπήρχαν ήδη στη συλλογή, οπότε οι διαφορετικές φωτογραφίες ήταν 72.')
PREFIX = 18  # 12 real map attempts and six actual unload acknowledgements.


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load_capture(path):
    if sha(path.read_bytes()) != ARTIFACT_SHA:
        raise ValueError('Original native artifact differs.')
    with zipfile.ZipFile(path) as archive:
        raw = archive.read('summary-evaluation.json')
    if sha(raw) != LEDGER_SHA:
        raise ValueError('Original ledger differs.')
    ledger = json.loads(raw)
    corpus = (ROOT / 'tests/fixtures/summary_quality_cases.json').read_bytes()
    if (sha(corpus) != CORPUS_SHA or ledger['corpus_sha256'] != CORPUS_SHA
            or ledger['source_before']['git_commit'] != PARENT or len(ledger['cases']) != 1):
        raise ValueError('Parent source binding differs.')
    case = ledger['cases'][0]
    fixture = next(item for item in json.loads(corpus)['cases'] if item['id'] == case['id'])
    chunks = e._summary_source_chunks(fixture['segments'], source_language='el')
    events = case['requests']
    if (fixture != case['fixture'] or chunks != case['source_chunks'] or len(events) != 33
            or not case['structural_pass'] or events[PREFIX]['phase'] != 'reduce'
            or events[PREFIX-1]['phase'] != 'unload'
            or any(event['phase'] not in {'map', 'unload'} for event in events[:PREFIX])):
        raise ValueError('Original case or event boundary differs.')
    return ledger, case, chunks


class PrefixStop(Exception):
    pass


def run_capture(ledger, case, chunks, *, trial, native, report, save):
    original_transport = e.local_ollama_json
    original_groups = e._summary_reduction_groups
    events = []
    groups_seen = []
    result = {'requests': events, 'first_reduction_groups': groups_seen,
              'mode': 'native-tail' if native else ('candidate-prefix' if trial else 'parent-full-replay')}
    report[result['mode']] = result
    save()
    cursor = 0
    stopped = False
    if native:
        runtime = qa.runtime_identity(e)
        expected = ledger['runtime_before']
        if (runtime['configured_model'] != expected['configured_model']
                or runtime['model']['digest'] != expected['model']['digest']
                or runtime['version'] != expected['version']
                or runtime['inference_options'] != expected['inference_options']):
            raise ValueError('Native runtime differs from original.')
        result['runtime'] = runtime

    def groups(notes, fixed):
        if not groups_seen:
            groups_seen.extend({'notes': deepcopy(group), 'protected': protected}
                               for group, protected in original_groups(notes, fixed))
        return original_groups(notes, fixed)

    def transport(path, request, *, timeout):
        nonlocal cursor, stopped
        control = e.is_ollama_control_request(request)
        phase = qa.summary_request_phase(request, control=control)
        if path != '/api/chat':
            raise ValueError('Unexpected transport path.')
        if stopped and control:
            # Local-only cleanup after deliberately interrupting the new request.
            result['synthetic_cleanup_after_stop'] = True
            return {'done': True, 'done_reason': 'unload'}
        if not trial or cursor < PREFIX:
            event = case['requests'][cursor]
            if (request != event['request'] or phase != event['phase']
                    or timeout != event['timeout_seconds']):
                raise AssertionError(f'Exact capture mismatch at event {cursor}.')
            cursor += 1
            events.append({**deepcopy(event), 'origin': 'retained-native-replay'})
            return deepcopy(event['response_json'])
        if cursor == PREFIX and not events[-1].get('origin') == 'fresh-native':
            if phase != 'reduce' or request == case['requests'][PREFIX]['request']:
                raise AssertionError('Expected first changed reduction.')
            if sum(item['protected'] and PAIR in item['notes'] for item in groups_seen) != 1:
                raise AssertionError('Exact recovered source was not protected.')
            if PAIR in request['messages'][-1]['content']:
                raise AssertionError('Protected count was sent to reduction.')
            result['first_changed_request'] = deepcopy(request)
            if not native:
                stopped = True
                raise PrefixStop()
        if phase not in {'reduce', 'synthesis', 'unload'}:
            raise AssertionError('The downstream trial may not rerun maps.')
        if not control and (len(request['messages'][-1]['content'].encode()) > 3200
                or request['options'] != {**ledger['runtime_before']['inference_options'],
                                          'num_predict': 384 if phase == 'reduce' else 2048}):
            raise AssertionError('Unbounded or changed model options.')
        event = {'kind': 'control' if control else 'inference', 'phase': phase,
                 'request': deepcopy(request), 'timeout_seconds': timeout, 'origin': 'fresh-native'}
        start = time.monotonic()
        try:
            response = original_transport(path, request, timeout=timeout)
            event['response_json'] = qa.safe_response(response)
            event['response_evidence_available'] = True
            return response
        except Exception as exc:
            event['error'] = f'{type(exc).__name__}: {exc}'
            raise
        finally:
            cursor += 1
            event['elapsed_seconds'] = round(time.monotonic() - start, 3)
            events.append(event)
            save()

    token = e._SUMMARY_DUPLICATE_COUNT_TRIAL.set(trial)
    segments = deepcopy(case['fixture']['segments'])
    e.local_ollama_json = transport
    e._summary_reduction_groups = groups
    try:
        output = e.summarize_segments(segments, 'el')
        result['output'] = output
        if not trial:
            if cursor != len(case['requests']) or output != case['record']['summary']:
                raise AssertionError('Parent replay result differs.')
            result['verified'] = True
        else:
            effective = qa.effective_summary_requests(case['fixture'], events, chunks)
            synthesis = [event for event in events if event['phase'] == 'synthesis']
            result['checks'] = {
                'source_requests': qa.source_requests_preserve_source(case['fixture'], chunks, events),
                'independent_synthesis_accounting': qa.synthesis_inputs_preserved(chunks, effective, duplicate_count_trial=True),
                'exact_count_in_synthesis': len(synthesis) == 1 and synthesis[0]['request']['messages'][-1]['content'].count(PAIR) == 1,
                'chapter_starts': [chapter['start'] for chapter in output['chapters']] == [group[0]['start'] for group in chunks],
                'final_unload': events[-1].get('response_json', {}).get('done_reason') == 'unload',
                'fresh_tail': all(event['origin'] == 'fresh-native' for event in events[PREFIX:]),
            }
            result['verified'] = all(result['checks'].values())
    except PrefixStop:
        if native or not trial or cursor != PREFIX or not stopped:
            raise
        result['verified'] = True
    finally:
        e._SUMMARY_DUPLICATE_COUNT_TRIAL.reset(token)
        e.local_ollama_json = original_transport
        e._summary_reduction_groups = original_groups
        if segments != case['fixture']['segments']:
            raise AssertionError('Source mutated.')
        save()
    return result.get('verified', False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifact', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--native', action='store_true')
    args = parser.parse_args()
    os.environ['LINKSCRIBE_OLLAMA_MODEL'] = 'qwen3:4b'
    os.environ['LINKSCRIBE_OLLAMA_THREADS'] = '4'
    os.environ.pop('LINKSCRIBE_OLLAMA_RETAIN_MODELS', None)
    files = [Path(__file__), ROOT / 'enhancements.py', ROOT / 'tests/evaluate_summary_quality.py',
             ROOT / 'tests/fixtures/summary_quality_cases.json']
    identities = lambda: {str(path.relative_to(ROOT)): sha(path.read_bytes()) for path in files}
    report = {'parent': PARENT, 'artifact': 16644884576, 'semantic_quality': 'unreviewed',
              'source_before': identities(), 'complete': False, 'passed': False}
    save = lambda: qa.checkpoint(args.output, report)
    save()
    try:
        ledger, case, chunks = load_capture(args.artifact)
        if not run_capture(ledger, case, chunks, trial=False, native=False, report=report, save=save):
            raise AssertionError('Parent replay did not pass.')
        report['passed'] = run_capture(ledger, case, chunks, trial=True, native=args.native, report=report, save=save)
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
