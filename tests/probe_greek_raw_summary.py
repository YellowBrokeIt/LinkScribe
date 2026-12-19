"""Isolated Qwen3 hard-switch trial using its explicit no-thinking template."""
import argparse
from copy import deepcopy
from pathlib import Path
import time

import enhancements as e
import probe_greek_plain_summary as plain

base = plain.base
PARENT = 'e4fd5cbf0cddd65f081f8e05e7f0704406a46417'
PRIOR_ARTIFACT = 17294230584
SOURCE_SHA = '3d2986296e7f03628576f571920f8d7ddbe656ed9e986ec22afdab589cb7bf04'
MARKERS = ('<|', '|>', '<think>', '</think>', '<tool_call>', '</tool_call>',
           '<tool_response>', '</tool_response>', '/think', '/no_think')


def raw_request(case):
    _, _, prompt, source, _, _ = plain.contract(case)
    model = e.ollama_settings('summary')[1]
    if model != 'qwen3:4b':
        raise ValueError('This trial requires the pinned Qwen3 model.')
    if any(marker in text for text in (prompt, source) for marker in MARKERS):
        raise ValueError('Raw template control marker in input; refusing inference.')
    # Match the official Qwen3 tokenizer template for system/user messages,
    # add_generation_prompt=True and enable_thinking=False, without tool use.
    wire = ('<|im_start|>system\n' + prompt + '<|im_end|>\n'
            '<|im_start|>user\n' + source + '<|im_end|>\n'
            '<|im_start|>assistant\n<think>\n\n</think>\n\n')
    return {'model': model, 'stream': False, 'raw': True, 'think': False,
            'prompt': wire, 'options': {**e.ollama_inference_options(), 'num_predict': 1024}}


def trial(case):
    body = raw_request(case)
    try:
        reply = e.local_ollama_json('/api/generate', body, timeout=240)
        if isinstance(reply, dict) and reply.get('done') is True and reply.get('done_reason') == 'length':
            raise e.EnhancementError('Raw summary exhausted its unchanged 1024-token generation budget.')
        if not isinstance(reply, dict) or reply.get('done') is not True or reply.get('done_reason') != 'stop':
            raise e.EnhancementError('Raw summary did not complete normally.')
        content = reply.get('response')
        if (reply.get('thinking') or not isinstance(content, str)
                or any(marker in content for marker in MARKERS)):
            raise e.EnhancementError('Raw summary returned reasoning, control markers or invalid text.')
        return plain.validate(case, content)
    finally:
        if not e._unload_phase_model({'model': body['model']}):
            raise e.EnhancementError('Raw summary model cleanup could not be confirmed.')


def inspect_template():
    model = e.ollama_settings('summary')[1]
    if model != 'qwen3:4b':
        raise ValueError('Unexpected template model.')
    result = e.local_ollama_json('/api/show', {'model': model}, timeout=10)
    template = result.get('template') if isinstance(result, dict) else None
    if not isinstance(template, str) or not template.strip() or len(template.encode('utf-8')) > 65536:
        raise ValueError('Missing or oversized installed chat template.')
    return {'template': template, 'template_sha256': base.sha(template.encode('utf-8')),
            'details': result.get('details'), 'capabilities': result.get('capabilities'),
            'parameters': result.get('parameters')}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    paths = (Path(__file__), Path(plain.__file__), base.ROOT / 'enhancements.py', base.CORPUS,
             Path(base.__file__), base.ROOT / 'tests/evaluate_summary_quality.py',
             base.ROOT / 'tests/probe_greek_window_synthesis.py')
    def fingerprint():
        return {str(p.relative_to(base.ROOT)): base.sha(p.read_bytes()) for p in paths}
    report = {'parent': PARENT, 'prior_artifact_id': PRIOR_ARTIFACT,
              'protocol': 'qwen3-raw-hard-no-think', 'source_before': fingerprint(),
              'semantic_quality': 'unreviewed', 'complete': False, 'cases': [], 'requests': []}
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
        if report['source_before']['enhancements.py'] != SOURCE_SHA:
            raise ValueError('Transport source changed; rebind explicitly.')
        if report['source_before']['tests/probe_greek_plain_summary.py'] != '09a29f289ff25dea6d5bb8de16a731b684e0e372b12b9b58a92dd742f0a7f016':
            raise ValueError('Plain protocol changed; rebind explicitly.')
        runtime = report['runtime'] = base.runtime_identity(e)
        if (runtime['model']['digest'] != base.MODEL_DIGEST or runtime['configured_model'] != 'qwen3:4b'
                or runtime['version'].get('version') != '0.40.12'):
            raise ValueError('Unexpected model or runtime identity.')
        report['installed_template'] = inspect_template()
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
