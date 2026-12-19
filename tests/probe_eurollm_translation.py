"""Isolated native EuroLLM screen using the unchanged translation pipeline."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import os
from pathlib import Path
import time

from evaluate_translation_quality import DEFAULT_CORPUS, atomic_checkpoint, evaluate, runtime_identity
from smoke_full_local_workflow import ProcessMemory, file_sha, rss_budget_passed
import enhancements

MODEL = 'linkscribe-eurollm:q8'
CASES = ('dev-el-en-people-and-roles', 'dev-en-el-bitcoin-amounts',
         'holdout-en-el-objects-and-times', 'long-en-el-community-archive',
         'long-el-en-library-meeting')
CONTEXT = 4096  # Published original EuroLLM context; no extrapolation.
BUDGET = 6144


def euro_plain_fragment(text, source, target, profile):
    """Use the publisher's translation prompt, not the generic JSON schema."""
    if profile != 'eurollm-plain':
        raise ValueError('Unexpected experimental profile.')
    names = {'en': 'English', 'el': 'Greek'}
    prompt = (f"Translate the following {names[source]} source text to {names[target]}:\n"
              f"{names[source]}: {text}\n{names[target]}: ")
    translated = enhancements._ollama({
        'task': 'translation', 'plain_text': True,
        'messages': [{'role': 'system', 'content': ''},
                     {'role': 'user', 'content': prompt}]})
    enhancements._validate_translation_text(translated)
    translated = translated.strip()
    if translated.startswith((f'{names[target]}:', '<|im_start|>', '<|im_end|>')):
        raise enhancements.EnhancementError('The experimental translation returned a role or language label.')
    return translated


@contextmanager
def native_context(protocol='json'):
    if protocol not in {'json', 'plain'}:
        raise ValueError('Unsupported experimental protocol.')
    previous = enhancements.ollama_inference_options
    previous_profile = enhancements.translation_profile
    previous_fragment = enhancements._translate_plain_fragment
    def options():
        return {**previous(), 'num_ctx': CONTEXT}
    enhancements.ollama_inference_options = options
    if protocol == 'plain':
        enhancements.translation_profile = lambda: 'eurollm-plain'
        enhancements._translate_plain_fragment = euro_plain_fragment
    try:
        yield
    finally:
        enhancements.ollama_inference_options = previous
        enhancements.translation_profile = previous_profile
        enhancements._translate_plain_fragment = previous_fragment


def run(pid, output, memory_output, protocol='json'):
    if protocol not in {'json', 'plain'}:
        raise ValueError('Unsupported experimental protocol.')
    output, memory_output = Path(output), Path(memory_output)
    if output.resolve() == memory_output.resolve() or output.exists() or memory_output.exists():
        raise ValueError('Use distinct new evidence paths.')
    if (enhancements.translation_backend() != 'ollama' or
            enhancements.ollama_settings('translation')[1] != MODEL or
            os.getenv('LINKSCRIBE_OLLAMA_THREADS') != '4' or
            os.getenv('LINKSCRIBE_OLLAMA_RETAIN_MODELS') == '1'):
        raise ValueError('Require isolated EuroLLM, four threads and normal model cleanup.')
    root = Path(__file__).resolve().parents[1]
    sources = [root / 'enhancements.py', root / 'marian_translation.py',
               Path(__file__), Path(__file__).with_name('evaluate_translation_quality.py'),
               Path(__file__).with_name('smoke_full_local_workflow.py'), DEFAULT_CORPUS]
    fingerprints = lambda: {str(p.relative_to(root)): file_sha(p) for p in sources}
    result = {'complete': False, 'passed': False, 'semantic_quality': 'unreviewed',
              'whole_machine_fit_approved': False, 'cases': list(CASES),
              'protocol': protocol, 'context_tokens': CONTEXT, 'budget_mib': BUDGET,
              'source_before': fingerprints()}
    sampler = None
    started = False
    start = time.monotonic()
    atomic_checkpoint(memory_output, result)
    try:
        sampler = ProcessMemory(pid)
        sampler.start()
        started = True
        sampler.verify_endpoint(enhancements.ollama_settings('translation')[0])
        with native_context(protocol):
            result['model_before'] = runtime_identity()
            report, code = evaluate(DEFAULT_CORPUS, output, case_ids=CASES, fail_on_review=True)
            result.update(evaluator_exit_code=code, translation_sha256=file_sha(output),
                          complete=report.get('complete') is True,
                          counts=report.get('counts'))
            result['model_after'] = runtime_identity()
        result['model_unchanged'] = result['model_before'] == result['model_after']
    except Exception as exc:
        result['error'] = {'type': type(exc).__name__, 'message': str(exc)}
    finally:
        if started:
            sampler.stop()
            result['memory'] = sampler.snapshot()
            result['memory_budget_passed'] = rss_budget_passed(result['memory'], BUDGET)
        result['source_after'] = fingerprints()
        result['source_unchanged'] = result['source_before'] == result['source_after']
        result['elapsed_seconds'] = round(time.monotonic() - start, 3)
        result['passed'] = bool(result['complete'] and result.get('evaluator_exit_code') == 0
            and result.get('model_unchanged') and result['source_unchanged']
            and result.get('memory_budget_passed') and result.get('memory', {}).get('measurement_complete')
            and not result.get('error'))
        atomic_checkpoint(memory_output, result)
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ollama-pid', type=int, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--memory-output', type=Path, required=True)
    parser.add_argument('--protocol', choices=('json', 'plain'), default='json')
    args = parser.parse_args()
    raise SystemExit(run(args.ollama_pid, args.output, args.memory_output, args.protocol))
