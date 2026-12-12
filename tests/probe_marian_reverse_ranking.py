"""Non-production N-best reverse-translation ranking on exposed corpora.

Lexical round-trip agreement is only a selection heuristic, not semantic QA.
References are retained for subsequent review and never sent to either model.
"""
from copy import deepcopy
from difflib import SequenceMatcher
import hashlib
import math
from pathlib import Path
import re
import time
import unicodedata

import enhancements as e
import marian_translation as m
from evaluate_translation_quality import atomic_checkpoint, read_corpus

ROOT = Path(__file__).resolve().parents[1]
CORPORA = {
    'translation_quality_cases.json': 'e9d2707985699072e69c7b08c5a08c284ecd355bd1bdb2acf5ce3a1829868626',
    'translation_quality_validation_v2.json': '2f31c4c9019d6bc821208c193a2344a9021c09124779afe21e775f05916e00f3',
}
MODELS = {'en-el': '9e3c1f85a1c3f180544d831f626dbe03f74eeb1c78089900d0ddf21fa0c5bd8f',
          'el-en': '66bc596962b53f56ea1e9412fb1612b6b2b4c405c99dd92709a62dbe3f5d240d'}


def cases():
    result = []
    for name, digest in CORPORA.items():
        path = ROOT / 'tests/fixtures' / name
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError('Exposed corpus fingerprint differs.')
        rows = read_corpus(path)["cases"]
        result.extend(row for row in rows if name.endswith('_v2.json') or row['split'] == 'development')
    return result


def score(source, reverse):
    def words(value):
        return re.findall(r'[^\W_]+', unicodedata.normalize('NFKC', value).casefold())
    a, b = words(source), words(reverse)
    return SequenceMatcher(None, a, b, autojunk=False).ratio() if a and b else 0.0


def choose(source, candidates):
    """Keep forward rank 0 unless a valid reverse candidate clearly improves."""
    for candidate in candidates:
        candidate['roundtrip_score'] = (score(source, candidate['reverse'])
                                        if candidate.get('complete') and candidate.get('reverse') else None)
    base = candidates[0]['roundtrip_score']
    valid = [i for i, c in enumerate(candidates) if c['roundtrip_score'] is not None]
    if base is None or not valid:
        return 0
    best = max(valid, key=lambda i: candidates[i]['roundtrip_score'])
    value = candidates[best]['roundtrip_score']
    return best if value >= 0.60 and value - base >= 0.10 else 0


def partition(rows, source, tokenizer):
    """Use exactly the maintained Marian source units and token bounds."""
    plans, units = [], []
    for row in rows:
        plan = []
        for translate, unit in m._text_units(row['text'], source):
            fragments = m._fragments(unit, tokenizer) if translate and unit.strip() else [unit]
            for fragment in fragments:
                if not translate or not fragment.strip():
                    plan.append({'literal': fragment})
                    continue
                before = fragment[:len(fragment) - len(fragment.lstrip())]
                after = fragment[len(fragment.rstrip()):]
                plan.append({'unit': len(units), 'before': before, 'after': after})
                units.append({'source': fragment.strip(), 'candidates': []})
        plans.append(plan)
    reconstructed = [''.join(p['literal'] if 'literal' in p else
                             p['before'] + units[p['unit']]['source'] + p['after'] for p in plan)
                     for plan in plans]
    if reconstructed != [row['text'] for row in rows]:
        raise ValueError('Source fragmentation changed text.')
    return plans, units


def forward(engine, tokenizer, decoder, units):
    for start in range(0, len(units), m.MAX_BATCH_ITEMS):
        batch = units[start:start + m.MAX_BATCH_ITEMS]
        tokens = [tokenizer.encode(unit['source'], out_type=str) for unit in batch]
        if any(not t or len(t) > m.MAX_SOURCE_TOKENS for t in tokens):
            raise ValueError('Source token limit exceeded.')
        outputs = engine.translate_batch(tokens, beam_size=4, num_hypotheses=4, return_scores=True,
                                         length_penalty=1.0, max_decoding_length=m.MAX_TARGET_TOKENS,
                                         max_input_length=0, return_end_token=True)
        if len(outputs) != len(batch):
            raise ValueError('Incomplete native candidate batch.')
        for unit, output in zip(batch, outputs):
            if not 1 <= len(output.hypotheses) <= 4 or len(output.scores) != len(output.hypotheses):
                raise ValueError('Invalid native hypothesis count.')
            for rank, (hyp, likelihood) in enumerate(zip(output.hypotheses, output.scores)):
                valid = bool(hyp and hyp[-1] == '</s>' and len(hyp) < m.MAX_TARGET_TOKENS)
                text = decoder.decode(hyp[:-1]).strip() if valid else ''
                if not math.isfinite(likelihood):
                    raise ValueError('Non-finite native hypothesis score.')
                candidate = {'rank': rank, 'tokens': hyp, 'native_score': likelihood, 'text': text}
                valid = valid and bool(text) and len(text.encode('utf-8')) <= m.MAX_OUTPUT_BYTES
                candidate['complete'] = valid
                unit['candidates'].append(candidate)
            if not unit['candidates'][0]['complete']:
                raise ValueError('Top native hypothesis is incomplete.')


def reverse(units, source, target):
    # Reverse only completed distinct strings, retaining all original ranks.
    unique = dict.fromkeys(c['text'] for u in units for c in u['candidates'] if c['complete'])
    texts = list(unique)
    for start in range(0, len(texts), m.MAX_BATCH_ITEMS):
        batch = texts[start:start + m.MAX_BATCH_ITEMS]
        try:
            rows = m.translate_segments([{'text': text} for text in batch], target, source)
            if len(rows) != len(batch):
                raise ValueError('Incomplete reverse batch.')
            unique.update(zip(batch, (row['text'] for row in rows)))
        except (m.TranslationError, ValueError) as exc:
            # Never rerun a failed batch or silently score missing evidence.
            unique.update((text, None) for text in batch)
            for u in units:
                for c in u['candidates']:
                    if c['complete'] and c['text'] in batch:
                        c['reverse_error'] = str(exc)
    for unit in units:
        for candidate in unit['candidates']:
            candidate['reverse'] = unique.get(candidate['text']) if candidate['complete'] else None
        unit['selected_rank'] = choose(unit['source'], unit['candidates'])


def assemble(rows, plans, units, *, selected):
    if len(rows) != len(plans):
        raise ValueError('Segment plan count differs.')
    return [{**row, 'text': ''.join(p['literal'] if 'literal' in p else p['before'] +
             units[p['unit']]['candidates'][units[p['unit']]['selected_rank'] if selected else 0]['text'] +
             p['after'] for p in plan)} for row, plan in zip(rows, plans)]


def guard(rows, result, source, target):
    if len(rows) != len(result) or [{**r, 'text': s['text']} for s, r in zip(rows, result)] != rows:
        return 'Segment provenance changed.'
    try:
        e._translation_result(rows, result, source, target)
    except e.EnhancementError as exc:
        return str(exc)
    return None


def identity(source, target, report):
    details = m.model_details(source, target)
    pair = source + '-' + target
    report['runtime'][pair] = details
    if (details['model_sha256'] != MODELS[pair] or details['ctranslate2'] != '4.9.1'
            or details['sentencepiece'] != '0.2.1' or details['settings']['intra_threads'] != 4):
        raise ValueError('Pinned model or runtime identity differs.')


def run(output):
    import resource
    report = {'complete': False, 'semantic_quality': 'unreviewed', 'production_change': False,
              'selection': 'Exposed v1 development and all exposed v2 cases; v3 not opened',
              'resource_scope': 'Single Linux process; excludes model setup, OS and browser',
              'heuristic': 'ordered word similarity; 0.60 minimum, 0.10 gain; ties keep forward rank',
              'corpora': CORPORA, 'runtime': {}, 'cases': [], 'phase_releases': []}
    started = time.monotonic()
    before = resource.getrusage(resource.RUSAGE_SELF)
    atomic_checkpoint(output, report)
    try:
        report['cases'] = [{'fixture': deepcopy(case)} for case in cases()]
        for source, target in [('en', 'el'), ('el', 'en')]:
            group = [record for record in report['cases'] if record['fixture']['source_language'] == source]
            try:
                identity(source, target, report)
                engine, tokenizer, decoder = m._load_model(source + '-' + target, str(m.cache_root()), m._threads())
                try:
                    for record in group:
                        rows = deepcopy(record['fixture']['segments'])
                        try:
                            record['baseline'] = m.translate_segments(rows, source, target)
                            record['baseline_guard_error'] = guard(rows, record['baseline'], source, target)
                            record['plans'], record['units'] = partition(rows, source, tokenizer)
                            forward(engine, tokenizer, decoder, record['units'])
                            record['nbest_top'] = assemble(rows, record['plans'], record['units'], selected=False)
                            record['top_matches_baseline'] = record['nbest_top'] == record['baseline']
                            record['forward_source_unchanged'] = rows == record['fixture']['segments']
                        except (m.TranslationError, ValueError, RuntimeError, MemoryError) as exc:
                            record['error'] = str(exc)
                        atomic_checkpoint(output, report)
                finally:
                    del engine, tokenizer, decoder
            finally:
                m.release_model()
                report['phase_releases'].append(m._load_model.cache_info().currsize == 0)
            try:
                identity(target, source, report)
                for record in group:
                    if 'error' in record:
                        continue
                    rows = deepcopy(record['fixture']['segments'])
                    reverse(record['units'], source, target)
                    record['ranked'] = assemble(rows, record['plans'], record['units'], selected=True)
                    record['ranked_guard_error'] = guard(rows, record['ranked'], source, target)
                    record['reverse_complete'] = all(c.get('reverse') for u in record['units'] for c in u['candidates'] if c['complete'])
                    record['source_unchanged'] = rows == record['fixture']['segments']
                    atomic_checkpoint(output, report)
            finally:
                m.release_model()
                report['phase_releases'].append(m._load_model.cache_info().currsize == 0)
        report['complete'] = len(report['cases']) == 18 and all('ranked' in r for r in report['cases'])
        report['structural_pass'] = report['complete'] and all(report['phase_releases']) and all(
            r['reverse_complete'] and r['source_unchanged'] and r['forward_source_unchanged']
            and r['top_matches_baseline'] and not r['ranked_guard_error'] for r in report['cases'])
    except Exception as exc:
        report['error'] = f'{type(exc).__name__}: {exc}'
    finally:
        after = resource.getrusage(resource.RUSAGE_SELF)
        report['elapsed_seconds'] = round(time.monotonic() - started, 3)
        report['cpu_seconds'] = round(after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime, 3)
        report['peak_rss_kib'] = after.ru_maxrss
        atomic_checkpoint(output, report)
    return 0 if report.get('structural_pass') else 1


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    raise SystemExit(run(parser.parse_args().output))
