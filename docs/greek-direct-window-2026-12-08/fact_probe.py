"""One-window diagnostic: factual propositions instead of overlapping output fields.

This is a development screen, not an application summary or a release gate.
"""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import re
import sys
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / 'tests')]
import enhancements as e
from smoke_full_local_workflow import ProcessMemory, file_sha, installed_model, rss_budget_passed
from measure_summary_memory import checkpoint, oom_snapshot, oom_deltas

CORPUS = ROOT / 'tests/fixtures/summary_quality_cases.json'
CASE = 'summary-long-el-photo-archive'
MODEL_DIGEST = '359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7'
PROMPT = (
    'Κατάγραψε τα ουσιώδη γεγονότα του αποσπάσματος σε χωριστές, πλήρεις προτάσεις. '
    'Διάβασε όλα τα τμήματα. Κράτησε ακριβείς αριθμούς, πρόσωπα, διορθώσεις, '
    'αρνήσεις, όρους αδειών, εκκρεμότητες και υπευθύνους. Μην συγχέεις πρόσωπα '
    'ή προτάσεις με αποφάσεις. Οι χρονικές σημάνσεις αφορούν την ηχογράφηση. '
    'Μην προσθέτεις τίτλο, περίληψη της εργασίας ή οδηγίες. Μόνο γεγονότα '
    'της πηγής, στα ελληνικά, στο μοναδικό πεδίο facts του JSON.'
)


def schema():
    return {'type': 'object', 'properties': {'facts': {'type': 'array',
        'minItems': 3, 'maxItems': 10, 'items': {'type': 'string',
        'minLength': 2, 'maxLength': 320}}}, 'required': ['facts'],
        'additionalProperties': False}


def first_window(segments):
    groups = e._summary_source_chunks(segments, source_language=None)
    if not groups or not groups[0]:
        raise ValueError('No source window.')
    group = groups[0]
    text = e._summary_excerpt(group)
    if len(text.encode('utf-8')) > e.MAX_SUMMARY_INPUT_BYTES:
        raise ValueError('Oversized source window.')
    return group, text


def admit(response, group, minimum=3, maximum=10):
    facts = response.get('facts') if isinstance(response, dict) and set(response) == {'facts'} else None
    if not isinstance(facts, list) or not minimum <= len(facts) <= maximum:
        raise ValueError('Expected only the bounded factual proposition array.')
    seen = set()
    for fact in facts:
        if (not isinstance(fact, str) or not 2 <= len(fact) < 320 or '\n' in fact or '\r' in fact
                or not fact.rstrip('»”\"’)]').endswith(('.', '!', '?', ';', ';'))
                or fact.rstrip('»”\"’)]').endswith(('..', '….'))):
            raise ValueError('Incomplete or oversized proposition.')
        e._require_summary_content(fact)
        key = ' '.join(re.sub(r'[^\w]+', ' ', fact.casefold()).split())
        if (key in seen or e._summary_instruction_placeholder(fact)
                or key in {label.casefold() for label in ('σύνοψη του αποσπάσματος', 'περίληψη του αποσπάσματος')}):
            raise ValueError('Duplicate or placeholder proposition.')
        seen.add(key)
    # Development-only coverage screen: every literal source number must remain.
    # This neither verifies its meaning nor approves arbitrary numeric summaries.
    numbers = lambda s: set(re.findall(r'\d+', s))
    source_numbers = numbers(' '.join(part['text'] for part in group))
    output_numbers = numbers(' '.join(facts))
    if source_numbers != output_numbers:
        raise ValueError('Source number coverage differs in development window.')
    return facts


@e._ollama_phase('summary')
def experiment(segments):
    group, text = first_window(segments)
    return admit(e._summary_call(PROMPT, text, response_schema=schema()), group)


@e._ollama_phase('summary')
def segment_experiment(segments):
    from segment_probe import collect
    group, _ = first_window(segments)
    return collect(group, e._summary_call, admit, schema, e.MAX_SUMMARY_INPUT_BYTES)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--ollama-pid', type=int, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Use a new report path.')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    segments = next(c['segments'] for c in json.loads(CORPUS.read_text(encoding='utf-8'))['cases'] if c['id'] == CASE)
    original = deepcopy(segments)
    group, text = first_window(segments)
    files = [CORPUS, ROOT / 'enhancements.py', ROOT / 'translation_weekdays.py', Path(__file__)]
    segmented = os.getenv('LINKSCRIBE_EXPERIMENT_SEGMENT_FACTS') == '1'
    if segmented:
        files.append(Path(__file__).with_name('segment_probe.py'))
    bindings = lambda: {str(f.relative_to(ROOT)): file_sha(f) for f in files}
    report = {'case': CASE, 'evidence_type': 'isolated_segment_fact_screen' if segmented else 'first_window_fact_screen', 'semantic_quality': 'unreviewed',
              'source_sha256_before': bindings(), 'source_segments': original, 'source_window': text,
              'source_window_bytes': len(text.encode()), 'events': [], 'complete': False,
              'resource_budget_mib': 6144, 'whole_machine_fit_approved': False}
    save = lambda: checkpoint(args.output, report)
    transport = e.local_ollama_json
    sampler = None
    started = False
    clock = time.monotonic()

    def recorded(path, payload=None, timeout=1.5):
        event = {'path': path, 'request': deepcopy(payload), 'timeout_seconds': timeout}
        report['events'].append(event)
        save()
        tick = time.monotonic()
        try:
            response = transport(path, payload, timeout=timeout)
            event['response_json'] = response
            return response
        except Exception as exc:
            event['error'] = {'type': type(exc).__name__, 'message': str(exc)}
            raise
        finally:
            event['elapsed_seconds'] = round(time.monotonic() - tick, 3)
            save()

    save()
    try:
        url, model = e.ollama_settings('summary')
        report['runtime'] = {'url': url, 'model': installed_model(transport('/api/tags'), model),
                             'version': transport('/api/version'), 'options': e.ollama_inference_options()}
        if (report['runtime']['model']['digest'] != MODEL_DIGEST or report['runtime']['version'] != {'version': '0.40.12'}
                or report['runtime']['options'].get('num_thread') != 4):
            raise ValueError('Unexpected model, runtime or CPU configuration.')
        sampler = ProcessMemory(args.ollama_pid)
        sampler.verify_endpoint(url)
        report['oom_before'] = oom_snapshot([sampler.self_process.pid, args.ollama_pid])
        sampler.start()
        started = True
        with patch.object(e, 'local_ollama_json', recorded):
            report['facts'] = (segment_experiment if segmented else experiment)(segments)
        report['complete'] = True
    except Exception as exc:
        report['error'] = {'type': type(exc).__name__, 'message': str(exc)}
    finally:
        report['cleanup_errors'] = []
        if sampler is not None:
            try:
                if started:
                    sampler.stop()
                report['memory'] = sampler.snapshot()
                report['rss_budget_passed'] = rss_budget_passed(report['memory'], 6144)
                report['oom_after'] = oom_snapshot([sampler.self_process.pid, args.ollama_pid])
                report['oom_deltas'] = oom_deltas(report.get('oom_before', {'files': {}}), report['oom_after'])
            except Exception as exc:
                report['cleanup_errors'].append(f'Memory measurement: {type(exc).__name__}: {exc}')
        try:
            report['source_unchanged'] = segments == original and report['source_sha256_before'] == bindings()
        except OSError as exc:
            report['source_unchanged'] = False
            report['cleanup_errors'].append(f'Final fingerprint: {exc}')
        report['elapsed_seconds'] = round(time.monotonic() - clock, 3)
        report['execution_pass'] = bool(report['complete'] and report['source_unchanged'] and report.get('rss_budget_passed') and report.get('memory', {}).get('measurement_complete') and not report['cleanup_errors'])
        save()
    print(json.dumps({key: report.get(key) for key in ('complete', 'execution_pass', 'elapsed_seconds', 'error')}))
    return 0 if report['execution_pass'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
