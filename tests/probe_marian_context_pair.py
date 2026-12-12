"""Development-only paired decoding; never replace the production translation."""
import argparse
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import time

import enhancements as e
import marian_translation as mt

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / 'tests/fixtures/translation_quality_cases.json'
CORPUS_SHA = 'e9d2707985699072e69c7b08c5a08c284ecd355bd1bdb2acf5ce3a1829868626'
CASE = 'dev-el-en-negation-scope'
MODEL_SHA = '66bc596962b53f56ea1e9412fb1612b6b2b4c405c99dd92709a62dbe3f5d240d'
PARENT = '52286d1fabddcd29ff60dc77bda080c96086b7f8'
ERROR = 'Paired translation cannot safely preserve the previous segment.'


def fixture():
    raw = CORPUS.read_bytes()
    if hashlib.sha256(raw).hexdigest() != CORPUS_SHA:
        raise ValueError('Development fixture changed.')
    return next(row for row in json.loads(raw)['cases'] if row['id'] == CASE)


def paired_source(segments):
    if len(segments) != 2:
        raise ValueError(ERROR)
    a, b = segments
    if not a.get('speaker') or a['speaker'] != b.get('speaker'):
        raise ValueError(ERROR)
    times = [s.get(k) for s in segments for k in ('start', 'end')]
    if (any(type(v) not in (int, float) or not math.isfinite(v) for v in times)
            or not 0 <= times[0] < times[1] <= times[2] < times[3]
            or times[2] - times[1] > 1):
        raise ValueError(ERROR)
    texts = [s.get('text') for s in segments]
    if any(not isinstance(t, str) or not t.strip() or t.strip()[-1] not in '.!?;;'
           or any(c in t for c in '\n\r«»“”"') for t in texts):
        raise ValueError(ERROR)
    return ' '.join(t.strip() for t in texts)


def decode_pair(engine, source_sp, target_sp, segments, baseline, *, forced, evidence):
    """One bounded native call. Admit a suffix only at an exact target boundary."""
    joined = paired_source(segments)
    previous = baseline[0]['text'].strip()
    source_tokens = source_sp.encode(joined, out_type=str)
    prefix = target_sp.encode(previous, out_type=str)
    if (not source_tokens or len(source_tokens) > mt.MAX_SOURCE_TOKENS
            or not prefix or len(prefix) >= mt.MAX_TARGET_TOKENS - 1
            or not previous or previous[-1] not in '.!?;'):
        raise ValueError(ERROR)
    options = dict(beam_size=4, length_penalty=1.0, max_decoding_length=mt.MAX_TARGET_TOKENS,
                   max_input_length=0, return_end_token=True)
    if forced:
        options['target_prefix'] = [prefix]
    evidence.update(source=joined, source_tokens=len(source_tokens),
                    prefix_tokens=len(prefix), forced=forced)
    started = time.monotonic()
    try:
        outputs = engine.translate_batch([source_tokens], **options)
    finally:
        evidence['elapsed_seconds'] = round(time.monotonic() - started, 3)
    if len(outputs) != 1 or not outputs[0].hypotheses:
        raise ValueError(ERROR)
    tokens = outputs[0].hypotheses[0]
    evidence['output_tokens'] = len(tokens)
    if not tokens or tokens[-1] != '</s>' or len(tokens) >= mt.MAX_TARGET_TOKENS:
        raise ValueError(ERROR)
    decoded = target_sp.decode(tokens[:-1]).strip()
    evidence['raw_output'] = decoded
    if (len(decoded.encode('utf-8')) > mt.MAX_OUTPUT_BYTES
            or (forced and tokens[:len(prefix)] != prefix)
            or not decoded.startswith(previous)
            or not decoded[len(previous):len(previous)+1].isspace()):
        raise ValueError(ERROR)
    suffix = decoded[len(previous):].strip()
    if (not suffix or suffix.startswith(previous) or '\n' in suffix or '\r' in suffix
            or suffix[-1] not in '.!?;'):
        raise ValueError(ERROR)
    original = segments[1]['text']
    leading = original[:len(original)-len(original.lstrip())]
    trailing = original[len(original.rstrip()):]
    candidate = [dict(baseline[0]), {**segments[1], 'text': leading + suffix + trailing}]
    return e._translation_result(segments, candidate, 'el', 'en')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report = {'parent': PARENT, 'prior_artifact': 16600560099, 'case': CASE,
              'semantic_quality': 'unreviewed', 'complete': False, 'trials': []}
    def save():
        args.output.parent.mkdir(parents=True, exist_ok=True)
        tmp = args.output.with_suffix('.tmp')
        tmp.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
        tmp.replace(args.output)
    save()
    try:
        row = fixture()
        segments = deepcopy(row['segments'])
        report['source'] = deepcopy(segments)
        report['runtime'] = runtime = mt.model_details('el', 'en')
        if (runtime['model_sha256'] != MODEL_SHA or runtime['ctranslate2'] != '4.9.1'
                or runtime['sentencepiece'] != '0.2.1' or runtime['settings']['intra_threads'] != 4):
            raise ValueError('Native runtime differs from prior evaluation.')
        start = time.monotonic()
        baseline = mt.translate_segments(segments, 'el', 'en')
        report['baseline_seconds'] = round(time.monotonic() - start, 3)
        report['baseline'] = e._translation_result(segments, baseline, 'el', 'en')
        engine, source_sp, target_sp = mt._load_model('el-en', str(mt.cache_root()), mt._threads())
        for forced in (False, True):
            entry = {'forced': forced, 'structural_pass': False}
            report['trials'].append(entry)
            try:
                entry['result'] = decode_pair(engine, source_sp, target_sp, segments, baseline,
                                              forced=forced, evidence=entry)
                entry['structural_pass'] = True
            except Exception as exc:
                entry['error'] = f'{type(exc).__name__}: {exc}'
            save()
        del engine, source_sp, target_sp
        if segments != report['source']:
            raise ValueError('Source mutated.')
    except Exception as exc:
        report['error'] = f'{type(exc).__name__}: {exc}'
    finally:
        mt.release_model()
        report['complete'] = True
        report['structural_pass'] = not report.get('error') and any(t['structural_pass'] for t in report['trials'])
        save()
    return 0 if report['structural_pass'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
