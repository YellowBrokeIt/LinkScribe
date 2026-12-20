"""Bounded native experiment and offline paired evidence check; not production ASR."""
from __future__ import annotations

import json
import math
from pathlib import Path
import re
import sys


SPEECH = ('stress', 'en', 'el')
CONTROLS = ('silence', 'noise')
OPTIONS = {'fanout3': {'best_of': 3}, 'penalty': {'repetition_penalty': 1.1}}


def trial_options(kwargs, variant):
    if variant != 'baseline' and variant not in OPTIONS:
        raise ValueError('Unknown variant')
    extra = OPTIONS.get(variant, {})
    if set(kwargs) & set(extra):
        raise ValueError('Production already sets experimental option')
    return dict(kwargs, **extra)


def words(text):
    return re.findall(r'[^\W_]+', text.casefold(), flags=re.UNICODE)


def contains(haystack, needle):
    return any(haystack[i:i+len(needle)] == needle for i in range(len(haystack)-len(needle)+1))


def compare(baseline, candidate, inputs):
    variant = candidate['variant']
    if baseline['variant'] != 'baseline' or variant not in OPTIONS or baseline['seed'] != candidate['seed']:
        raise ValueError('Wrong paired variant or seed')
    expected = set(SPEECH + CONTROLS)
    if any(set(report['cases']) != expected for report in (baseline, candidate)) or set(inputs) != expected:
        raise ValueError('Incomplete paired evidence')
    rows = {}
    failures = []
    for key in SPEECH + CONTROLS:
        a, b = baseline['cases'][key], candidate['cases'][key]
        spec = inputs[key]
        for case in (a, b):
            if case['source_sha256'] != spec['sha256'] or case['decoded'] != [{'samples': spec['samples'], 'sha256': spec['decoded_sha256']}]:
                raise ValueError(f'{key}: different source/PCM')
            if not math.isfinite(case['elapsed_seconds']) or case['elapsed_seconds'] <= 0:
                raise ValueError(f'{key}: invalid runtime')
        if [trial_options(call, variant) for call in a['calls']] != b['calls']:
            raise ValueError(f'{key}: unexpected decoder options')
        row = rows[key] = {'seconds': [a['elapsed_seconds'], b['elapsed_seconds']],
                           'threshold_messages': [sum(c['profile']['threshold_failure_messages'].values()) for c in (a, b)]}
        if key in CONTROLS:
            if any('No spoken words were detected' not in c.get('error', '') or c.get('segments') for c in (a, b)):
                failures.append(f'{key}: control did not reject speech')
            continue
        for case in (a, b):
            previous = 0.0
            for s in case.get('segments', []):
                start, end = s['start'], s['end']
                if not (math.isfinite(start) and math.isfinite(end) and previous <= start < end <= spec['samples']/16000 + 0.000001):
                    raise ValueError(f'{key}: invalid segment timing')
                previous = end
            if not case.get('segments') or case.get('error') or 'word_edits' not in case:
                raise ValueError(f'{key}: missing speech output')
        if a['language'] != b['language'] or a['warnings'] != b['warnings']:
            failures.append(f'{key}: language or warnings changed')
        for metric in ('reference_words', 'word_errors', 'deletions', 'insertions', 'substitutions'):
            pair = [c['word_edits'][metric] for c in (a, b)]
            if any(type(n) is not int or n < 0 for n in pair):
                raise ValueError(f'{key}: invalid edit count')
            row[metric] = pair
        if row['reference_words'][0] != row['reference_words'][1] or not row['reference_words'][0]:
            raise ValueError(f'{key}: reference word count differs')
        for i in range(2):
            if row['word_errors'][i] != sum(row[m][i] for m in ('deletions', 'insertions', 'substitutions')):
                raise ValueError(f'{key}: inconsistent edit counts')
        for metric in ('word_errors', 'deletions', 'insertions', 'substitutions'):
            if row[metric][1] > row[metric][0]:
                failures.append(f'{key}: {metric} increased')
        if key == 'stress':
            anchors = ('The next archive topic is harbor lighthouse', 'The next archive topic is winter garden')
            row['anchors'] = [[contains(words(' '.join(s['text'] for s in c['segments'])), words(anchor)) for anchor in anchors] for c in (a, b)]
            if not all(row['anchors'][0]) or not all(row['anchors'][1]):
                failures.append('stress: opening or closing anchor lost')
    speedup = 1 - rows['stress']['seconds'][1] / rows['stress']['seconds'][0]
    if speedup < 0.10:
        failures.append('stress: less than 10% elapsed-time improvement')
    return {'variant': variant, 'screen_pass': not failures, 'failures': failures,
            'stress_speedup_fraction': speedup, 'cases': rows,
            'semantic_quality': 'unreviewed', 'release_approval': False}


def main(argv):
    if len(argv) == 2 and argv[0] == 'compare':
        root = Path(argv[1])
        load = lambda name: json.loads((root / (name + '.json')).read_text(encoding='utf-8'))
        report = compare(load('baseline'), load('fanout3'), load('inputs'))
        (root / 'comparison.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
        print(json.dumps(report))
        return int(not report['screen_pass'])
    import qa_asr_retry_pressure as worker
    if argv == ['preflight']:
        worker.worker_imports()
        return 0
    phase, work, *rest = argv
    if phase == 'prepare':
        worker.prepare(Path(work))
        return 0
    if phase not in ('baseline', 'fanout3'):
        raise ValueError('Unknown native phase')
    worker.trial_options = trial_options
    return worker.run(Path(work), Path(rest[0]), phase)


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
