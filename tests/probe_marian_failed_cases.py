#!/usr/bin/env python3
"""Focused native Marian regression on two exposed Qwen failures, not a holdout."""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
from pathlib import Path
import resource
import sys
import time

import enhancements
import marian_translation as mt
import evaluate_translation_quality as evaluator

ROOT = Path(__file__).resolve().parents[1]
CASE_IDS = ('holdout-en-el-objects-and-times', 'long-en-el-community-archive')
CORPUS_SHA = 'e9d2707985699072e69c7b08c5a08c284ecd355bd1bdb2acf5ce3a1829868626'
SOURCE_HASHES = {
    'enhancements.py': 'ab847a9e0b17702417d868e3e3ab05db1ae0e964d8ee3e01fb89f4a2e6ba5e51',
    'marian_translation.py': '5de63b99bb3383a59527a7d33775a066745a1806ef973d4d8e74db28ca7aa22f',
}
PAIR = 'en-el'
MODEL_SHA = '9e3c1f85a1c3f180544d831f626dbe03f74eeb1c78089900d0ddf21fa0c5bd8f'
VERSIONS = {'ctranslate2': '4.9.1', 'sentencepiece': '0.2.1'}
BUDGET_MIB = 6144


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_source():
    actual = {name: sha(ROOT / name) for name in SOURCE_HASHES}
    if actual != SOURCE_HASHES or sha(evaluator.DEFAULT_CORPUS) != CORPUS_SHA:
        raise ValueError('Production source or exposed corpus changed; review and rebind explicitly.')
    selected = evaluator.select_cases(evaluator.read_corpus(evaluator.DEFAULT_CORPUS), CASE_IDS)
    if (len(selected) != len(CASE_IDS) or
            any((case['source_language'], case['target_language']) != ('en', 'el') for case in selected)):
        raise ValueError('Expected exactly the two exposed English-to-Greek cases.')
    return actual


def verify_runtime():
    if enhancements.translation_backend() != 'marian' or mt._threads() != 4:
        raise ValueError('Expected optional Marian backend, exactly four configured CPU threads.')
    actual_versions = {name: importlib.metadata.version(name) for name in VERSIONS}
    if actual_versions != VERSIONS:
        raise ValueError('Native runtime versions differ from the prior measured trial.')
    # Verify existing production cache by size and content; do not download or
    # silently substitute another model from within the evaluator.
    manifest = mt._read_manifest(mt.cache_root() / PAIR, PAIR, verify_files=True)
    if (manifest['files']['model.bin']['sha256'] != MODEL_SHA or
            manifest.get('converter_version') != VERSIONS['ctranslate2']):
        raise ValueError('Converted model or converter differs from prior native trial.')
    return {'pair': PAIR, 'model_sha256': MODEL_SHA, 'versions': actual_versions,
            'archive_sha256': mt.MODEL_SPECS[PAIR]['archive_sha256']}


def evaluate(output):
    # Linux ru_maxrss is KiB (macOS uses bytes). The hosted job is Linux-only.
    if sys.platform != 'linux':
        raise ValueError('This measured trial requires Linux ru_maxrss units.')
    output = Path(output).resolve()
    if output.is_relative_to(ROOT):
        raise ValueError('Trial output must be outside the repository source tree.')
    before = verify_source()
    runtime = verify_runtime()
    context_window = mt._context_window('en', 'el')
    started = time.monotonic()
    report, status = evaluator.evaluate(evaluator.DEFAULT_CORPUS, output, case_ids=CASE_IDS,
                                        fail_on_review=True)
    try:
        source_unchanged = before == verify_source()
    except (OSError, ValueError):
        source_unchanged = False
    identity = (report.get('runtime') or {}).get('models', {})
    model = identity.get(PAIR, {})
    runtime_matches = (set(identity) == {PAIR} and model.get('model_sha256') == MODEL_SHA
                       and model.get('archive_sha256') == runtime['archive_sha256']
                       and all(model.get(k) == v for k, v in VERSIONS.items())
                       and model.get('settings', {}).get('intra_threads') == 4)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    # Report the process high-water mark, not OS/browser or setup peak.
    # The outer workflow also records actual setup resource usage separately.
    report['focused_trial'] = {
        'prior_failed_run': 49752105920, 'prior_marian_run': 48935581340,
        'case_ids': list(CASE_IDS), 'source_unchanged': source_unchanged,
        'context_window': context_window,
        'runtime_matches': runtime_matches, 'verified_runtime': runtime,
        'probe_sha256': sha(__file__), 'elapsed_seconds': round(time.monotonic() - started, 3),
        'peak_self_rss_mib': round(peak, 3), 'process_memory_budget_mib': BUDGET_MIB,
        'process_memory_budget_passed': peak <= BUDGET_MIB,
        'whole_machine_fit_approved': False, 'semantic_quality': 'unreviewed',
        'scope': 'Previously exposed regression cases; optional backend; Linux evaluator process only. '
                 'No default switch, holdout approval, or application resource qualification.',
    }
    evaluator.atomic_checkpoint(output, report)
    return int(bool(status) or not source_unchanged or not runtime_matches or peak > BUDGET_MIB)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    return evaluate(args.output)


if __name__ == '__main__':
    raise SystemExit(main())
