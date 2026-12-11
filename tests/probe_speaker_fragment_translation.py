"""Focused native development replay of the retained 21 speaker-aligned segments."""
import argparse
import ast
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys

import enhancements as e
from evaluate_translation_quality import atomic_checkpoint, observe_requests, runtime_identity

ROOT = Path(__file__).resolve().parents[1]
SOURCE_FILE = ROOT / 'tests/test_combined_echo_worker_replay.py'
SOURCE_SHA = '44a9b59dd016c51b3bbafcae11b1b136bc3ffce9cea6d7e943b38d8e121584eb'
CANDIDATE_SHA = '3d00196a39780692e82b9ff0e274caf3d635f32223e7f6dd46be8d8598bac1fc'
MODEL_DIGEST = '359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7'


def retained_source():
    # Literal fixture extraction avoids importing the application or ASR dependencies.
    tree = ast.parse(SOURCE_FILE.read_text(encoding='utf-8'))
    source, = [ast.literal_eval(node.value) for node in tree.body
               if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'SOURCE' for t in node.targets)]
    raw = json.dumps(source, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()
    if hashlib.sha256(raw).hexdigest() != SOURCE_SHA:
        raise ValueError('Retained source changed; do not silently rebind the experiment.')
    return source


def candidate_digest():
    return hashlib.sha256((ROOT / 'enhancements.py').read_bytes()).hexdigest()


def check_requests(source, events, report):
    inference = [event for event in events if event['kind'] == 'inference']
    controls = [event for event in events if event['kind'] == 'control']
    if not 1 <= len(inference) <= 3:
        raise ValueError('Unexpected number of inference calls.')
    for event in inference:
        req = event['request']
        if (req['model'] != 'qwen3:4b' or req['options'].get('num_thread') != 4
                or event['timeout_seconds'] != 240):
            raise ValueError('Native inference settings changed.')
    for offset, event in enumerate(inference[1:], 1):
        retry = event['request']
        for start in (0, 12):
            raw = '\n'.join(row['text'] for row in source[start:start + 12])
            if retry['messages'][-1]['content'] == raw:
                report['raw_retry_exercised'] = True
                report['raw_retry_source_start'] = start
                first = inference[offset - 1]['request']
                if first['format'] != retry['format'] or first['options'] != retry['options']:
                    raise ValueError('Raw retry changed decoding settings.')
    if not controls or events[-1]['kind'] != 'control':
        raise ValueError('Final model unload was not observed.')
    for event in controls:
        response = json.loads(event.get('response_json', 'null'))
        if not isinstance(response, dict) or response.get('done') is not True or response.get('done_reason') != 'unload':
            raise ValueError('Model unload was not acknowledged.')


def run(output):
    report = {'parent_artifact': 16545085506, 'source_sha256': SOURCE_SHA,
              'semantic_quality': 'unreviewed', 'complete': False, 'structural_pass': False,
              'raw_retry_exercised': False, 'requests': []}
    save = lambda: atomic_checkpoint(output, report)
    save()
    try:
        report['candidate_sha256'] = candidate_digest()
        if report['candidate_sha256'] != CANDIDATE_SHA:
            raise ValueError('Candidate source differs from the tested experiment.')
        source = retained_source()
        report['source'] = deepcopy(source)
        report['runtime'] = runtime_identity()
        identity = report['runtime']
        if (identity.get('configured_model') != 'qwen3:4b' or identity.get('ollama_version') != '0.40.12'
                or identity.get('translation_profile') != 'json' or identity['model']['digest'] != MODEL_DIGEST):
            raise ValueError('Model or runtime differs from the previous native run.')
        with observe_requests(report['requests'], save):
            try:
                report['translation'] = e.translate_segments(source, 'el', 'en')
            except Exception as exc:
                report['inference_error'] = f'{type(exc).__name__}: {exc}'
            check_requests(source, report['requests'], report)
        if 'inference_error' in report:
            raise ValueError('Native translation did not complete; see inference_error.')
        translated = report['translation']
        if source != report['source'] or len(translated) != len(source):
            raise ValueError('Original source or segment count changed.')
        for original, result in zip(source, translated):
            if {**result, 'text': original['text']} != original or not result['text'].strip():
                raise ValueError('Translation changed segment metadata or returned empty speech.')
        report['structural_pass'] = True
    except Exception as exc:
        report['error'] = f'{type(exc).__name__}: {exc}'
    finally:
        report['complete'] = True
        save()
    return 0 if report['structural_pass'] else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    sys.exit(run(parser.parse_args().output))
