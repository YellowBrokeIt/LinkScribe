"""Focused native development run of bounded speaker-fragment request packing."""
import argparse
import ast
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import sys

import enhancements as e
from evaluate_translation_quality import atomic_checkpoint, observe_requests, runtime_identity

ROOT = Path(__file__).resolve().parents[1]
SOURCE_SHA = '44a9b59dd016c51b3bbafcae11b1b136bc3ffce9cea6d7e943b38d8e121584eb'
CANDIDATE_SHA = 'df2a831d9adfa58a9bed9eac3ee2a64ca30c1279dc6db58f1068d19e7d5775a2'
MODEL_DIGEST = '359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7'


def retained_source():
    tree = ast.parse((ROOT / 'tests/test_combined_echo_worker_replay.py').read_text(encoding='utf-8'))
    source, = [ast.literal_eval(node.value) for node in tree.body
               if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'SOURCE' for t in node.targets)]
    raw = json.dumps(source, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()
    if hashlib.sha256(raw).hexdigest() != SOURCE_SHA:
        raise ValueError('Retained source changed.')
    return source


def check_requests(source, events, report):
    inference = [event for event in events if event['kind'] == 'inference']
    controls = [event for event in events if event['kind'] == 'control']
    if not 1 <= len(inference) <= 3:
        raise ValueError('Unexpected number of inference calls.')
    expected = [[row['text'] for row in source[:9]], [row['text'] for row in source[9:]]]
    seen = []
    for event in inference:
        req = event['request']
        if (req['model'] != 'qwen3:4b' or req['options'].get('num_thread') != 4
                or event['timeout_seconds'] != 240):
            raise ValueError('Native inference settings changed.')
        user = req['messages'][-1]['content']
        if 'JSON input: ' not in user:
            continue  # Retain actual specialized retries without treating them as ordinary batches.
        encoded = user.split('JSON input: ', 1)[1]
        items = json.loads(encoded)
        texts = [item['text'] for item in items]
        if (len(encoded.encode('utf-8')) > e.MAX_JSON_TRANSLATION_INPUT_BYTES
                or len(items) > e.MAX_TRANSLATION_BATCH_ITEMS
                or [item['id'] for item in items] != list(range(len(items)))):
            raise ValueError('Request exceeds the unchanged source contract.')
        schema = req['format']['properties']['translations']
        if schema['minItems'] != len(items) or schema['maxItems'] != len(items):
            raise ValueError('Request schema does not match source cardinality.')
        if texts in expected and texts not in seen:
            seen.append(texts)
    first_user = inference[0]['request']['messages'][-1]['content']
    if 'JSON input: ' not in first_user or json.loads(first_user.split('JSON input: ', 1)[1]) != json.loads(e._translation_json(expected[0])):
        raise ValueError('First ordinary request did not end at the intended sentence boundary.')
    report['ordinary_batch_counts'] = [len(batch) for batch in seen]
    if seen != expected[:len(seen)]:
        raise ValueError('Ordinary requests changed source order.')
    if 'inference_error' not in report and seen != expected:
        raise ValueError('Completed translation did not exercise both intended batches.')
    if not controls or events[-1]['kind'] != 'control':
        raise ValueError('Final model unload was not observed.')
    for event in controls:
        response = json.loads(event.get('response_json', 'null'))
        if not isinstance(response, dict) or response.get('done') is not True or response.get('done_reason') != 'unload':
            raise ValueError('Model unload was not acknowledged.')


def run(output):
    report = {'parent_artifact': 16573639537, 'source_sha256': SOURCE_SHA,
              'semantic_quality': 'unreviewed', 'complete': False, 'structural_pass': False,
              'ordinary_batch_counts': [], 'requests': []}
    save = lambda: atomic_checkpoint(output, report)
    save()
    try:
        report['candidate_sha256'] = hashlib.sha256((ROOT / 'enhancements.py').read_bytes()).hexdigest()
        if report['candidate_sha256'] != CANDIDATE_SHA or os.environ.get('LINKSCRIBE_EXPERIMENT_SPEAKER_BATCH_PACKING') != '1':
            raise ValueError('Exact candidate source or experiment setting differs.')
        source = retained_source()
        report['source'] = deepcopy(source)
        report['runtime'] = runtime_identity()
        identity = report['runtime']
        if (identity.get('configured_model') != 'qwen3:4b' or identity.get('ollama_version') != '0.40.12'
                or identity.get('translation_profile') != 'json' or identity['model']['digest'] != MODEL_DIGEST):
            raise ValueError('Model or runtime differs from previous native run.')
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
