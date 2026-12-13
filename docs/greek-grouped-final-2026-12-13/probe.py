#!/usr/bin/env python3
"""Replay the original ledger and verify one changed final request; not semantic approval."""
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
PARENT_SHA = 'a5cf6bc69f1d020b5ebc56b4840d36d84b2e5d2b0d3910c375a5c9fbb9817d6a'
FAILED_SHA = '3fcbe7d17e89d2097dfa99cb9022e28ba26ed9d15e6b639b65cfa81710ddfaaf'
TRIAL = 'LINKSCRIBE_EXPERIMENT_GREEK_GROUPED_SYNTHESIS'


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def load(path, checksum, member):
    if digest(path.read_bytes()) != checksum:
        raise ValueError('Retained artifact checksum mismatch')
    with zipfile.ZipFile(path) as archive:
        return json.loads(archive.read(member))


def project(event):
    reply = event['response_json']
    if reply.get('done') is not True or reply.get('done_reason') == 'length':
        raise ValueError('Incomplete generation')
    fields = json.loads(reply['message']['content'])
    assert set(fields) == {'sentences', 'key_points'}
    overview, extra = fields['sentences'], fields['key_points']
    assert isinstance(overview, list) and 2 <= len(overview) <= 4
    assert isinstance(extra, list) and 1 <= len(extra) <= 4
    assert all(isinstance(s, str) and s.strip() for s in overview + extra)
    result = {'summary': ' '.join(overview), 'key_points': overview + extra}
    view = deepcopy(event)
    view['request']['format'] = qa.expected_greek_compact_synthesis_schema()
    view['response_json']['message']['content'] = json.dumps(result, ensure_ascii=False)
    assert qa.compact_synthesis_contract(view) and qa.summary_response_scripts_preserved(event)
    return result, view


def run(ledger, captured, mode, report, save):
    baseline = mode == 'parent-replay'
    native = mode == 'native-tail'
    events, case = captured['requests'], captured['fixture']
    record = report[mode] = {'requests': [], 'verified': False}
    cursor = 0
    original = e.local_ollama_json
    if native:
        actual, expected = qa.runtime_identity(e), ledger['runtime_before']
        assert all(actual[k] == expected[k] for k in ('configured_model', 'version', 'inference_options'))
        assert actual['model']['digest'] == expected['model']['digest']
        record['runtime'] = actual
    synthetic = {'sentences': ['Η ομάδα παρέλαβε 96 αρχεία.', 'Η δημόσια επιλογή περιλαμβάνει 54 εικόνες.'],
                 'key_points': ['Για 6 υπήρχε άρνηση και για 12 εκκρεμούσε απάντηση.']}

    def transport(path, request, *, timeout):
        nonlocal cursor
        assert path == '/api/chat' and cursor < len(events)
        prior = events[cursor]
        phase = qa.summary_request_phase(request, control=e.is_ollama_control_request(request))
        assert phase == prior['phase'] and timeout == prior['timeout_seconds']
        index = cursor
        if baseline or index != 30:
            assert request == prior['request'], f'Exact request mismatch at {index}'
        else:
            check = deepcopy(request)
            check['format'] = prior['request']['format']
            check['messages'][0] = prior['request']['messages'][0]
            assert check == prior['request']
            assert request['format'] != prior['request']['format']
            assert request['messages'][0] != prior['request']['messages'][0]
            assert set(request['format']['properties']) == {'sentences', 'key_points'}
        cursor += 1
        if baseline or index < 30 or (index == 31 and not native):
            record['requests'].append({**deepcopy(prior), 'origin': 'retained-native-replay'})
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
            record['requests'].append(event)
            save()

    segments = deepcopy(case['segments'])
    chunks = e._summary_source_chunks(segments, source_language='el')
    assert chunks == captured['source_chunks']
    previous = os.environ.get(TRIAL)
    if baseline:
        os.environ.pop(TRIAL, None)
    else:
        os.environ[TRIAL] = '1'
    e.local_ollama_json = transport
    try:
        output = e.summarize_segments(segments, 'el')
        record['output'] = output
        assert not baseline and cursor == 32
        projected, view = project(record['requests'][30])
        adapted = deepcopy(record['requests'])
        adapted[30] = view
        effective = qa.effective_summary_requests(case, adapted, chunks)
        unload = record['requests'][31]
        checks = {'exact_prefix': cursor == 32,
                  'source_coverage': qa.source_requests_preserve_source(case, chunks, adapted),
                  'unchanged_note_chain': qa.synthesis_inputs_preserved(chunks, effective),
                  'source_appendices': qa.greek_closing_source_projection_preserved(case, chunks, effective, output),
                  'key_points_exact': output['key_points'] == projected['key_points'],
                  'chapter_starts': [x['start'] for x in output['chapters']] == list(dict.fromkeys(c[0]['start'] for c in chunks)),
                  'source_unmodified': segments == case['segments'],
                  'unload_acknowledged': unload.get('response_json', {}).get('done_reason') == 'unload'
                  and (not native or unload['origin'] == 'fresh-native')}
        record['checks'] = checks
        record['verified'] = all(checks.values())
    except e.EnhancementError as exc:
        record['error'] = str(exc)
        record['verified'] = baseline and cursor == 32 and captured['job']['warnings'] == ['Summary: ' + str(exc)]
        if not baseline:
            raise
    finally:
        e.local_ollama_json = original
        if previous is None:
            os.environ.pop(TRIAL, None)
        else:
            os.environ[TRIAL] = previous
        save()
    assert record['verified'], mode + ' verification failed'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifact', type=Path, required=True)
    parser.add_argument('--failed-artifact', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--native', action='store_true')
    args = parser.parse_args()
    os.environ['LINKSCRIBE_OLLAMA_MODEL'] = 'qwen3:4b'
    os.environ['LINKSCRIBE_OLLAMA_THREADS'] = '4'
    os.environ.pop('LINKSCRIBE_OLLAMA_RETAIN_MODELS', None)
    files = [Path(__file__), ROOT / 'enhancements.py', ROOT / 'tests/evaluate_summary_quality.py']
    identities = lambda: {str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in files}
    report = {'source_before': identities(), 'semantic_quality': 'unreviewed', 'passed': False}
    save = lambda: qa.checkpoint(args.output, report)
    try:
        ledger = load(args.artifact, PARENT_SHA, 'summary-evaluation.json')
        failed = load(args.failed_artifact, FAILED_SHA, 'native-tail.json')
        captured = ledger['cases'][0]
        corpus = (ROOT / 'tests/fixtures/summary_quality_cases.json').read_bytes()
        assert digest(corpus) == ledger['corpus_sha256']
        assert captured['fixture'] == next(c for c in json.loads(corpus)['cases'] if c['id'] == 'summary-long-el-photo-archive')
        assert not captured['structural_pass'] and len(captured['requests']) == 32
        assert ledger['source_before'] == ledger['source_after'] and failed['source_before'] == failed['source_after']
        for name in ('app.py', 'library.py', 'library_backup.py', 'batch_store.py', 'tests/evaluate_summary_quality.py'):
            assert digest((ROOT / name).read_bytes()) == ledger['source_before']['sha256'][name]
        native = failed['native-tail']['requests']
        assert len(native) == 32 and native[30]['origin'] == native[31]['origin'] == 'fresh-native'
        assert all(native[i]['request'] == captured['requests'][i]['request'] for i in range(30))
        assert native[31]['response_json']['done_reason'] == 'unload'
        response = json.loads(native[30]['response_json']['message']['content'])
        assert any(i > len(response['sentences']) for i in response['summary_ids'] + response['key_points'])
        try:
            e._project_greek_grouped_final(response)
        except e.EnhancementError:
            report['previous_native_invalid_reference_rejected'] = True
        else:
            raise AssertionError('Previous invalid response accepted')
        for mode in ('parent-replay', 'synthetic-tail') + (('native-tail',) if args.native else ()):
            run(ledger, captured, mode, report, save)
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
