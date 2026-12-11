"""One native synthesis request on the exact retained a8f2fd0 timeout input.

Development trial only: map/reduction are not rerun and no application result
is saved. Missing upstream facts cannot be recovered by this trial.
"""
from copy import deepcopy
import argparse
import hashlib
import json
from pathlib import Path
import re
import time

import enhancements as e

FIXTURE = Path(__file__).parent / 'fixtures/greek_synthesis_timeout_2026_12_11.txt'
LEDGER_SHA = '50fff796f7b60d22c0f9c9d14cdcfdaef5d125ad8f776b08b1544f81b1ac45a9'
MODEL_DIGEST = '359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7'


def ledger():
    raw = FIXTURE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != LEDGER_SHA or len(raw) > e.MAX_SUMMARY_INPUT_BYTES:
        raise ValueError('Retained synthesis input changed.')
    return raw.decode('utf-8')


def schema():
    compact = e._greek_compact_synthesis_schema()['properties']
    def positions(maximum):
        return {'type': 'array', 'minItems': 1, 'maxItems': maximum,
                'items': {'type': 'integer', 'minimum': 1, 'maximum': 12}}
    fields = {'sentences': {'type': 'array', 'minItems': 1, 'maxItems': 12,
                           'items': compact['key_points']['items']},
              'summary_ids': positions(4), 'key_points': positions(e.MAX_SUMMARY_KEY_POINTS)}
    return {'type': 'object', 'properties': fields, 'required': list(fields), 'additionalProperties': False}


def project(response):
    error = 'Invalid indexed compact Greek synthesis.'
    if not isinstance(response, dict) or set(response) != {'sentences', 'summary_ids', 'key_points'}:
        raise e.EnhancementError(error)
    facts = response['sentences']
    if not isinstance(facts, list) or not 1 <= len(facts) <= 12:
        raise e.EnhancementError(error)
    for key, limit in [('summary_ids', 4), ('key_points', e.MAX_SUMMARY_KEY_POINTS)]:
        ids = response[key]
        if (not isinstance(ids, list) or not 1 <= len(ids) <= limit
                or any(type(i) is not int or not 1 <= i <= len(facts) for i in ids)
                or len(set(ids)) != len(ids)):
            raise e.EnhancementError(error)
    if set(response['summary_ids'] + response['key_points']) != set(range(1, len(facts) + 1)):
        raise e.EnhancementError(error)
    # Validate every generated fact, not merely those selected for highlights.
    e._project_greek_direct_indexed({'sentences': facts, 'key_points': [1]})
    spec = schema()['properties']['sentences']['items']
    for fact in facts:
        if fact != fact.strip() or len(fact.rstrip('»”\"’)]')) >= spec['maxLength'] - 1 or not re.fullmatch(spec['pattern'], fact):
            raise e.EnhancementError(error)
    projected = {'summary': ' '.join(facts[i - 1] for i in response['summary_ids']),
                 'key_points': [facts[i - 1] for i in response['key_points']]}
    e._validate_greek_compact_synthesis(projected)
    return e._summary_result(projected, [])


def trial(text):
    # Keep the original grounding clauses but replace only the duplicated
    # prose-output task. Existing compact limits and the public shape remain.
    old = e._greek_synthesis_prompt(has_closing_source=False, has_speakers=True, compact=True)
    rest = old[old.index('Αυτοτελείς ολοκληρωμένες προτάσεις'):]
    prompt = ('Διάβασε όλες τις χρονολογικές σημειώσεις. Γράψε στο sentences έως 12 σύντομες '
              'αυτοτελείς πραγματολογικές προτάσεις, μία φορά την καθεμία. Στο summary_ids '
              'βάλε τους αριθμούς 1 έως 12 των προτάσεων που σχηματίζουν τη σύνοψη '
              '(έως 4 προτάσεις, στόχος 35–45 λέξεις, κάτω από 420 χαρακτήρες συνολικά). '
              'Στο key_points βάλε έως 8 αριθμούς προτάσεων των σημαντικότερων γεγονότων. '
              'Αρίθμηση από 1, χωρίς επανάληψη μέσα στην ίδια λίστα. Κάθε πρόταση '
              'να χρησιμοποιείται τουλάχιστον σε μία λίστα. ' + rest)
    with e._ollama_phase('summary'):
        answer = e._summary_call(prompt, text, response_schema=schema(), num_predict=1024)
        e._check_summary_scripts(text, answer)
        return project(answer)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report = {'parent': 'a8f2fd0f3e0508e0d1ae39306176a01dc6cb889b',
              'artifact_id': 16564495784, 'ledger_sha256': LEDGER_SHA,
              'complete': False, 'structural_pass': False, 'semantic_quality': 'unreviewed', 'requests': []}
    def save():
        args.output.parent.mkdir(parents=True, exist_ok=True)
        temporary = args.output.with_suffix('.tmp')
        temporary.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        temporary.replace(args.output)
    save()
    original = e.local_ollama_json
    def capture(path, payload=None, timeout=1.5):
        event = {'path': path, 'request': deepcopy(payload), 'timeout': timeout}
        started = time.monotonic()
        try:
            response = original(path, payload, timeout=timeout)
            event['response'] = deepcopy(response)
            return response
        except Exception as exc:
            event['error'] = f'{type(exc).__name__}: {exc}'
            raise
        finally:
            event['elapsed_seconds'] = round(time.monotonic() - started, 3)
            report['requests'].append(event)
            save()
    try:
        _, model = e.ollama_settings('summary')
        version = original('/api/version')
        tags = original('/api/tags')
        report['runtime'] = {'model': model, 'version': version, 'tags': tags,
                             'options': e.ollama_inference_options()}
        if (model != 'qwen3:4b' or version.get('version') != '0.40.12'
                or not any(m.get('name') == model and m.get('digest') == MODEL_DIGEST for m in tags.get('models', []))
                or e.ollama_inference_options().get('num_thread') != 4):
            raise ValueError('Unexpected trial model, runtime or CPU configuration.')
        text = ledger()
        e.local_ollama_json = capture
        report['result'] = trial(text)
        report['structural_pass'] = True
    except Exception as exc:
        report['error'] = f'{type(exc).__name__}: {exc}'
    finally:
        e.local_ollama_json = original
        report['complete'] = True
        save()
    print(json.dumps({k: report.get(k) for k in ('structural_pass', 'error', 'semantic_quality')}))
    return 0 if report['structural_pass'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
