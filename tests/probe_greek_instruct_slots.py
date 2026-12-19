"""Bounded source-slot screen using the observed Instruct weights; not production."""
import argparse
from copy import deepcopy
from pathlib import Path
import time

import enhancements as e
import probe_greek_source_slots as base
from smoke_full_local_workflow import ProcessMemory, rss_budget_passed

MODEL = 'qwen3:4b-instruct-2507-q4_K_M'
DIGEST = '0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0'
PARENT = '9d315541a400e84b6e1fe9b6839b52a4271667e4'
OPTIONS = {'temperature': 0, 'num_ctx': 8192, 'num_predict': 1024, 'num_thread': 4}
SOURCE_PINS = {
    'enhancements.py': '3d2986296e7f03628576f571920f8d7ddbe656ed9e986ec22afdab589cb7bf04',
    'tests/probe_greek_source_slots.py': '721a0f1da6e0298896cd9c4fc263294433349ef56d905af20c1386cbd982eef4',
    'tests/fixtures/summary_quality_cases.json': '0b241fc12d8a86e4fab50ecb8a3371588c6e8bc67754c782fcc5ef996001c830',
    'tests/evaluate_summary_quality.py': '1eedd77a60b3c77b2a0af4f94cab4dcf31d860b921d1774cccf7e00fd7c44b9b',
    'tests/probe_greek_window_synthesis.py': 'cee770e6fc675a86444803cfa0285265fb760933f48862ffe73c13ae54a4a7b4',
    'tests/smoke_full_local_workflow.py': 'c49f0bfe8e065b6615b7098b17aa9cb8dc49ba34bc52ed1ed98f2291ef5f4a04',
}
MARKERS = ('<|', '|>', '<think>', '</think>', '<tool_call>', '</tool_call>',
           '<tool_response>', '</tool_response>', '/think', '/no_think')


def verify_runtime(runtime):
    model = runtime.get('model', {})
    details = model.get('details', {})
    if (runtime.get('configured_model') != MODEL or model.get('name') != MODEL
            or model.get('digest') != DIGEST or runtime.get('version', {}).get('version') != '0.40.12'
            or details.get('quantization_level') != 'Q4_K_M' or details.get('family') != 'qwen3'
            or model.get('size') != 2497293803):
        raise ValueError('Unexpected pinned model or runtime identity.')


def validate_reply(case, reply):
    if not isinstance(reply, dict) or reply.get('done') is not True or reply.get('done_reason') != 'stop':
        raise e.EnhancementError('Source-slot summary did not complete normally.')
    message = reply.get('message')
    if not isinstance(message, dict) or message.get('thinking') or message.get('tool_calls'):
        raise e.EnhancementError('Source-slot summary returned reasoning or invalid message.')
    content = message.get('content')
    if not isinstance(content, str) or any(marker in content for marker in MARKERS):
        raise e.EnhancementError('Source-slot summary returned invalid text.')
    try:
        if len(content.encode('utf-8')) > 8192:
            raise ValueError('Oversized response.')
        fields = e._strict_model_json(content)
    except (ValueError, RecursionError) as exc:
        raise e.EnhancementError('Invalid source-slot JSON.') from exc
    result = base.validate(case, fields)
    speech, _, _, _, source, _ = base.request_contract(case)
    e._check_summary_scripts(source, fields)
    e._reject_greek_conditional_postponement(speech, result['summary'])
    for point in result['key_points']:
        e._reject_greek_conditional_postponement(speech, point)
    return result


def trial(case):
    _, _, prompt, schema, source, _ = base.request_contract(case)
    if e.ollama_settings('summary')[1] != MODEL:
        raise ValueError('Unexpected configured model.')
    if any(marker in text for text in (prompt, source) for marker in MARKERS):
        raise ValueError('Control marker in input; refusing trial.')
    options = {**e.ollama_inference_options(), 'num_predict': 1024}
    if options != OPTIONS:
        raise ValueError('Unexpected trial inference options.')
    body = {'model': MODEL, 'stream': False, 'options': options, 'format': schema,
            'messages': [{'role': 'system', 'content': prompt}, {'role': 'user', 'content': source}]}
    try:
        return validate_reply(case, e.local_ollama_json('/api/chat', body, timeout=240))
    finally:
        if not e._unload_phase_model({'model': MODEL}):
            raise e.EnhancementError('Source-slot model cleanup could not be confirmed.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--ollama-pid', type=int, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Use a new report path.')
    paths = [base.ROOT / name for name in SOURCE_PINS] + [Path(__file__)]
    def fingerprint():
        return {str(p.relative_to(base.ROOT)): base.sha(p.read_bytes()) for p in paths}
    report = {'parent': PARENT, 'prior_artifact_id': 17298277334, 'protocol': 'instruct-source-slots',
              'source_before': fingerprint(), 'semantic_quality': 'unreviewed', 'complete': False,
              'cases': [], 'requests': [], 'memory_budget_mib': 6144}
    original = e.local_ollama_json
    sampler = None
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
        verify_runtime(report['runtime'])
        sampler = ProcessMemory(args.ollama_pid)
        sampler.verify_endpoint(report['runtime']['url'])
        sampler.start()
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
        verify_runtime(report['runtime_after'])
    except Exception as exc:
        report['error'] = f'{type(exc).__name__}: {exc}'
    finally:
        e.local_ollama_json = original
        if sampler is not None:
            try:
                sampler.stop()
                report['memory'] = sampler.snapshot()
                report['memory_budget_passed'] = rss_budget_passed(report['memory'], 6144)
            except Exception as exc:
                report['memory_error'] = f'{type(exc).__name__}: {exc}'
        report['source_after'] = fingerprint()
        report['complete'] = True
        report['structural_pass'] = (not report.get('error') and report['source_after'] == report['source_before']
            and len(report['cases']) == len(base.CASE_IDS) and all(row['structural_pass'] for row in report['cases']))
        report['execution_pass'] = (report['structural_pass'] and report.get('memory_budget_passed') is True
            and report.get('memory', {}).get('measurement_complete') is True and not report.get('memory_error'))
        base.checkpoint(args.output, report)
    return 0 if report['execution_pass'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
