"""Compare current Greek sentence isolation with bounded adjacent context.

Only previously exposed Greek-to-English regression cases are selected. No
reference text is passed to the production translator. The result is a native
comparison, not approval of either model or whole-machine resource fit.
"""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import resource
import sys
import time

import evaluate_translation_quality as evaluator
import marian_translation as mt
import enhancements

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / 'tests/fixtures/translation_quality_validation_v2.json'
CORPUS_SHA256 = '2f31c4c9019d6bc821208c193a2344a9021c09124779afe21e775f05916e00f3'
MODEL_SHA256 = '66bc596962b53f56ea1e9412fb1612b6b2b4c405c99dd92709a62dbe3f5d240d'
BUDGET_MIB = 6144
CASES = (
    'v2-holdout-el-en-ferry-counterfactual', 'v2-holdout-el-en-alarm-evidence',
    'v2-holdout-el-en-pottery-transcript', 'v2-holdout-el-en-maintenance-quotation',
    'v2-long-el-en-model-railway', 'v2-long-el-en-garden-audio-tour',
)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def identity():
    if not mt.cache_status()['pairs_cached']['el-en']:
        raise ValueError('Prepare the pinned public Greek-to-English model first.')
    model = mt.model_details('el', 'en')
    if (model['model_sha256'] != MODEL_SHA256 or model['ctranslate2'] != '4.9.1'
            or model['sentencepiece'] != '0.2.1' or model['settings']['intra_threads'] != 4):
        raise ValueError('Native model identity or runtime differs from the frozen baseline.')
    return {'backend': 'marian-ctranslate2', 'task': 'translation', 'models': {'el-en': model}}


def run(output):
    output = Path(output)
    if not sys.platform.startswith('linux'):
        raise ValueError('This resource comparison requires Linux ru_maxrss units.')
    if enhancements.translation_backend() != 'marian' or os.getenv('LINKSCRIBE_TRANSLATION_THREADS') != '4':
        raise ValueError('Select the isolated Marian backend with four threads.')
    if sha(CORPUS) != CORPUS_SHA256:
        raise ValueError('The exposed comparison corpus changed.')
    paths = [ROOT / 'marian_translation.py', ROOT / 'enhancements.py',
             Path(evaluator.__file__), Path(__file__), CORPUS]
    fingerprints = lambda: {str(p.relative_to(ROOT)): sha(p) for p in paths}
    output.mkdir(parents=True, exist_ok=True)
    report_path = output / 'comparison.json'
    if any((output / name).exists() for name in ('comparison.json', 'isolated.json', 'paired.json')):
        raise ValueError('Use a new evidence directory; do not overwrite a comparison.')
    report = {'complete': False, 'semantic_quality': 'unreviewed',
              'whole_machine_fit_approved': False, 'case_ids': list(CASES),
              'source_before': fingerprints(), 'process_budget_mib': BUDGET_MIB,
              'memory_scope': 'Linux peak RSS of the evaluation Python process only; excludes setup, OS, browser and other processes.',
              'profiles': {}}
    original_grouping = mt._context_text_units
    original_identity = evaluator.runtime_identity
    started = time.monotonic()
    evaluator.atomic_checkpoint(report_path, report)
    try:
        evaluator.runtime_identity = identity
        for name, grouping in (('isolated', lambda text, source, tokenizer: mt._text_units(text, source)),
                               ('paired', original_grouping)):
            mt._context_text_units = grouping
            path = output / (name + '.json')
            result, code = evaluator.evaluate(CORPUS, path, case_ids=CASES, fail_on_review=True)
            native = all(case['request_count'] > 0 and all(
                request.get('raw_evidence_available') is True for request in case['requests'])
                for case in result['cases'])
            report['profiles'][name] = {'complete': result['complete'], 'exit_code': code,
                'counts': result['counts'], 'runtime': result['runtime'],
                'case_ids': result['selection']['case_ids'], 'actual_native_responses': native,
                'sha256': sha(path)}
            evaluator.atomic_checkpoint(report_path, report)
        report['complete'] = all(p['complete'] and p['actual_native_responses'] and
                                 p['case_ids'] == list(CASES) for p in report['profiles'].values())
        report['same_model'] = (report['profiles']['isolated']['runtime'] ==
                                report['profiles']['paired']['runtime'])
    except Exception as exc:
        report['error'] = {'type': type(exc).__name__, 'message': str(exc)}
    finally:
        mt._context_text_units = original_grouping
        evaluator.runtime_identity = original_identity
        mt.release_model()
        report['source_after'] = fingerprints()
        report['source_unchanged'] = report['source_before'] == report['source_after']
        report['peak_process_rss_bytes'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
        report['memory_budget_passed'] = 0 < report['peak_process_rss_bytes'] <= BUDGET_MIB * 1024**2
        report['elapsed_seconds'] = round(time.monotonic() - started, 3)
        report['automatic_candidate_pass'] = bool(report['complete'] and report.get('same_model')
            and report['source_unchanged'] and report['memory_budget_passed']
            and report['profiles'].get('paired', {}).get('exit_code') == 0 and not report.get('error'))
        evaluator.atomic_checkpoint(report_path, report)
    return 0 if report['automatic_candidate_pass'] else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    raise SystemExit(run(args.output))
