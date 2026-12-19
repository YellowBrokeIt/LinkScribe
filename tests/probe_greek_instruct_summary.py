"""Screen the explicit non-thinking Qwen3 Instruct weights; not production."""
import argparse
from copy import deepcopy
from pathlib import Path
import re
import time

import enhancements as e
import probe_greek_plain_summary as plain

base = plain.base
MODEL = 'qwen3:4b-instruct-2507-q4_K_M'
DIGEST_PREFIX = '0edcdef34593'  # Published registry identifier, not the full digest.
PARENT = 'd7740ce2a88210c20bbbf67faffda8dd61f1f57d'
SOURCE_PINS = {
    'enhancements.py': '3d2986296e7f03628576f571920f8d7ddbe656ed9e986ec22afdab589cb7bf04',
    'tests/probe_greek_plain_summary.py': '09a29f289ff25dea6d5bb8de16a731b684e0e372b12b9b58a92dd742f0a7f016',
    'tests/fixtures/summary_quality_cases.json': '0b241fc12d8a86e4fab50ecb8a3371588c6e8bc67754c782fcc5ef996001c830',
    'tests/probe_greek_source_slots.py': '721a0f1da6e0298896cd9c4fc263294433349ef56d905af20c1386cbd982eef4',
    'tests/evaluate_summary_quality.py': '1eedd77a60b3c77b2a0af4f94cab4dcf31d860b921d1774cccf7e00fd7c44b9b',
    'tests/probe_greek_window_synthesis.py': 'cee770e6fc675a86444803cfa0285265fb760933f48862ffe73c13ae54a4a7b4',
}
OPTIONS = {'temperature': 0, 'num_ctx': 8192, 'num_predict': 1024, 'num_thread': 4}
MARKERS = ('<|', '|>', '<think>', '</think>', '<tool_call>', '</tool_call>',
           '<tool_response>', '</tool_response>', '/think', '/no_think')


def verify_runtime(runtime):
    model = runtime.get('model', {})
    digest = model.get('digest', '')
    if (runtime.get('configured_model') != MODEL or model.get('name') != MODEL
            or not isinstance(digest, str) or not re.fullmatch(r'[0-9a-f]{64}', digest)
            or not digest.startswith(DIGEST_PREFIX)
            or runtime.get('version', {}).get('version') != '0.40.12'
            or model.get('details', {}).get('quantization_level') != 'Q4_K_M'
            or model.get('details', {}).get('family') != 'qwen3'
            or type(model.get('size')) is not int or not 0 < model['size'] <= 3_000_000_000):
        raise ValueError('Unexpected Instruct model or runtime identity.')
    return digest


def trial(case):
    _, _, prompt, source, _, _ = plain.contract(case)
    if e.ollama_settings('summary')[1] != MODEL:
        raise ValueError('This trial requires the explicit Instruct model.')
    if any(marker in text for text in (prompt, source) for marker in MARKERS):
        raise ValueError('Control marker in input; refusing trial.')
    options = {**e.ollama_inference_options(), 'num_predict': 1024}
    if options != OPTIONS:
        raise ValueError('Unexpected trial inference options.')
    body = {'model': MODEL, 'stream': False, 'options': options,
            'messages': [{'role': 'system', 'content': prompt}, {'role': 'user', 'content': source}]}
    try:
        reply = e.local_ollama_json('/api/chat', body, timeout=240)
        if not isinstance(reply, dict) or reply.get('done') is not True or reply.get('done_reason') != 'stop':
            raise e.EnhancementError('Instruct summary did not complete normally.')
        message = reply.get('message')
        if not isinstance(message, dict) or message.get('thinking') or message.get('tool_calls'):
            raise e.EnhancementError('Instruct summary returned reasoning or invalid message.')
        content = message.get('content')
        if not isinstance(content, str) or any(marker in content for marker in MARKERS):
            raise e.EnhancementError('Instruct summary returned control markers or invalid text.')
        return plain.validate(case, content)
    finally:
        if not e._unload_phase_model({'model': MODEL}):
            raise e.EnhancementError('Instruct summary model cleanup could not be confirmed.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    paths = [base.ROOT / name for name in SOURCE_PINS] + [Path(__file__)]
    def fingerprint():
        return {str(p.relative_to(base.ROOT)): base.sha(p.read_bytes()) for p in paths}
    report = {'parent': PARENT, 'prior_artifact_id': 17295029860, 'protocol': 'qwen3-instruct-2507-chat',
              'source_before': fingerprint(), 'semantic_quality': 'unreviewed', 'complete': False,
              'cases': [], 'requests': []}
    original = e.local_ollama_json
    def capture(path, payload=None, *, timeout=10):
        row = {'path': path, 'request': deepcopy(payload), 'timeout': timeout}
        started = time.monotonic()
        try:
            reply = original(path, payload, timeout=timeout)
            row['response'] = base.safe_response(reply)
            return reply
        except Exception as exc:
            row['error'] = f'{type(exc).__name__}: {exc}'
            raise
        finally:
            row['elapsed_seconds'] = round(time.monotonic() - started, 3)
            report['requests'].append(row)
            base.checkpoint(args.output, report)
    base.checkpoint(args.output, report)
    try:
        if any(report['source_before'][name] != digest for name, digest in SOURCE_PINS.items()):
            raise ValueError('Pinned trial dependencies changed.')
        report['runtime'] = base.runtime_identity(e)
        report['actual_model_digest'] = verify_runtime(report['runtime'])
        shown = e.local_ollama_json('/api/show', {'model': MODEL}, timeout=10)
        template = shown.get('template') if isinstance(shown, dict) else None
        if not isinstance(template, str) or not template.strip() or len(template.encode('utf-8')) > 65536:
            raise ValueError('Missing or oversized installed chat template.')
        report['installed_template'] = {'template': template, 'template_sha256': base.sha(template.encode('utf-8')),
                                        'capabilities': shown.get('capabilities'), 'parameters': shown.get('parameters')}
        base.checkpoint(args.output, report)
        e.local_ollama_json = capture
        for case in base.cases():
            row = {'id': case['id'], 'request_start': len(report['requests']), 'structural_pass': False}
            report['cases'].append(row)
            started = time.monotonic()
            try:
                row['result'] = trial(case)
                row['structural_pass'] = True
            except Exception as exc:
                row['error'] = f'{type(exc).__name__}: {exc}'
            row['elapsed_seconds'] = round(time.monotonic() - started, 3)
            row['request_end'] = len(report['requests'])
            base.checkpoint(args.output, report)
            print(row['id'], row['structural_pass'], row['elapsed_seconds'], flush=True)
            if row.get('error', '').endswith('cleanup could not be confirmed.'):
                break
        report['runtime_after'] = base.runtime_identity(e)
        if verify_runtime(report['runtime_after']) != report['actual_model_digest']:
            raise ValueError('Model digest changed during trial.')
    except Exception as exc:
        report['error'] = f'{type(exc).__name__}: {exc}'
    finally:
        e.local_ollama_json = original
        report['source_after'] = fingerprint()
        report['complete'] = True
        report['structural_pass'] = (not report.get('error') and report['source_after'] == report['source_before']
            and len(report['cases']) == len(base.CASE_IDS) and all(row['structural_pass'] for row in report['cases']))
        base.checkpoint(args.output, report)
    return 0 if report['structural_pass'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
