#!/usr/bin/env python3
"""One-request development trial: remove forced character endings, not local limits."""
from copy import deepcopy
import argparse
import hashlib
import json
from pathlib import Path
import time

import enhancements as e
from evaluate_summary_quality import checkpoint, runtime_identity, safe_response

ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / 'tests/fixtures/summary_quality_cases.json'
PARENT = 'd85ad8447bf75e2f82bb5702fe2443f0a8459668'
MODEL = 'qwen3:4b'
MODEL_DIGEST = '359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7'
CORPUS_SHA = '0b241fc12d8a86e4fab50ecb8a3371588c6e8bc67754c782fcc5ef996001c830'
SOURCE_SHA = '21c11e3b58f0e6fa281265eea8f0e669c1e7f1c3786aa9cdc75c1bf7dc3046cc'
REQUEST_SHA = 'bb13ea4f70e9320393675532341b8bc34a620c6054b40703d3bb902a2a24af04'
SOURCE_CODE_SHA = 'ee81f7e213adb8db0ebceeb1b89376bd0e95d47a6b3b2bd365fc3bab5420fa27'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(value):
    return sha(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode())


def parent_request():
    raw = CORPUS.read_bytes()
    if sha(raw) != CORPUS_SHA or sha((ROOT / 'enhancements.py').read_bytes()) != SOURCE_CODE_SHA:
        raise ValueError('Trial source binding changed.')
    case = next(c for c in json.loads(raw)['cases'] if c['id'] == 'summary-long-en-board-game-day')
    source = e._summary_excerpt(e._summary_source_chunks(case['segments'], source_language='en')[0])
    if sha(source.encode()) != SOURCE_SHA:
        raise ValueError('Original source group changed.')
    request = {'model': MODEL, 'stream': False, 'messages': [
        {'role': 'system', 'content': e._english_fact_note_prompt(include_chapter=True)},
        {'role': 'user', 'content': source}],
        'options': {'temperature': 0, 'num_ctx': 8192, 'num_predict': 384, 'num_thread': 4},
        'format': e._english_fact_note_schema(include_chapter=True), 'think': False}
    if digest(request) != REQUEST_SHA:
        raise ValueError('Original native request changed.')
    return request


def trial_request():
    request = parent_request()
    # Native maxLength plus terminal punctuation appears to have forced two clipped facts to
    # end with a period. Let generation stop naturally; local admission stays
    # at or below the old limits. Total generated tokens are unchanged.
    request['format']['properties']['notes']['items'] = {'type': 'string', 'minLength': 1}
    return request


def validate(source, response):
    e._check_summary_scripts(source, response)
    checked = e._english_fact_note(response, include_chapter=True)
    if any(len(fact) >= 138 for fact in response['notes']):
        raise e.EnhancementError('Trial fact reached the original character ceiling.')
    e._summary_note(checked, e.MAX_SUMMARY_NOTE_BYTES)
    return checked


def trial():
    request = trial_request()
    with e._ollama_phase('summary'):
        response = e._summary_call(request['messages'][0]['content'], request['messages'][1]['content'],
                                   response_schema=request['format'], num_predict=384)
        return validate(request['messages'][1]['content'], response)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    paths = (Path(__file__), ROOT / 'enhancements.py', CORPUS, ROOT / 'tests/evaluate_summary_quality.py')
    before = {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in paths}
    report = {'parent': PARENT, 'artifact_id': 16644703487, 'source_before': before,
              'semantic_quality': 'unreviewed', 'complete': False, 'structural_pass': False, 'requests': []}
    checkpoint(args.output, report)
    original = e.local_ollama_json

    def capture(path, payload=None, *, timeout=10):
        event = {'path': path, 'request': deepcopy(payload), 'timeout': timeout}
        started = time.monotonic()
        try:
            if path != '/api/chat' or (not e.is_ollama_control_request(payload) and payload != trial_request()):
                raise ValueError('Trial attempted an unbound request.')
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
        if (report['runtime']['model']['digest'] != MODEL_DIGEST
                or report['runtime']['configured_model'] != MODEL
                or report['runtime']['version'].get('version') != '0.40.12'):
            raise ValueError('Configured model or runtime differs from the parent.')
        e.local_ollama_json = capture
        report['result'] = trial()
    except Exception as exc:
        report['error'] = f'{type(exc).__name__}: {exc}'
    finally:
        e.local_ollama_json = original
        report['source_after'] = {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in paths}
        events = report['requests']
        report['complete'] = True
        report['structural_pass'] = (not report.get('error') and 'result' in report
            and report['source_after'] == before and len(events) == 2
            and events[0]['request'] == trial_request()
            and e.is_ollama_control_request(events[1]['request'])
            and events[1].get('response', {}).get('done_reason') == 'unload'
            and all('error' not in event for event in events))
        checkpoint(args.output, report)
    return 0 if report['structural_pass'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
