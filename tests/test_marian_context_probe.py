"""Isolated Marian context trial. No production default or acceptance changes."""
from copy import deepcopy
import hashlib
from pathlib import Path
import re
import time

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
PARAGRAPH = re.compile(r'((?:\r?\n[ \t]*){2,})')


def context_units(text, source, tokenizer):
    """Pack adjacent sentences, but never across quotes or paragraph breaks."""
    pending = ''
    for translate, unit in m._text_units(text, source):
        for part in PARAGRAPH.split(unit):
            if not part:
                continue
            if not translate or PARAGRAPH.fullmatch(part):
                if pending:
                    yield True, pending
                    pending = ''
                yield False, part
                continue
            for fragment in m._fragments(part, tokenizer):
                if pending and len(tokenizer.encode((pending + fragment).strip(), out_type=str)) > m.MAX_SOURCE_TOKENS:
                    yield True, pending
                    pending = ''
                pending += fragment
    if pending:
        yield True, pending


def contextual_translate(rows, source, engine, tokenizer, decoder):
    results = []
    plans = []
    for row in rows:
        plan = list(context_units(row['text'], source, tokenizer))
        if ''.join(unit for _, unit in plan) != row['text']:
            raise ValueError('Context plan changed source text.')
        slots = [unit for _, unit in plan]
        active = [(i, unit) for i, (translate, unit) in enumerate(plan) if translate and unit.strip()]
        for start in range(0, len(active), m.MAX_BATCH_ITEMS):
            batch = active[start:start + m.MAX_BATCH_ITEMS]
            output = m._translate_batch(engine, tokenizer, decoder, [unit.strip() for _, unit in batch])
            for (index, unit), translated in zip(batch, output):
                before = unit[:len(unit) - len(unit.lstrip())]
                after = unit[len(unit.rstrip()):]
                slots[index] = before + translated + after
        results.append({**row, 'text': ''.join(slots)})
        plans.append([{'translate': flag, 'source': unit, 'output': slot} for (flag, unit), slot in zip(plan, slots)])
    return results, plans


def fixtures():
    result = []
    for name, digest in CORPORA.items():
        path = ROOT / 'tests/fixtures' / name
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError('Exposed corpus fingerprint differs.')
        result.extend(row for row in read_corpus(path)['cases']
                      if name.endswith('_v2.json') or row['split'] == 'development')
    return result


def run(output):
    import resource
    report = {'complete': False, 'semantic_quality': 'unreviewed', 'production_change': False,
              'resource_scope': 'Single Linux process; excludes setup, OS and browser',
              'corpora': CORPORA, 'cases': [], 'runtime': {}, 'phase_releases': []}
    started = time.monotonic()
    before = resource.getrusage(resource.RUSAGE_SELF)
    atomic_checkpoint(output, report)
    try:
        report['cases'] = [{'fixture': deepcopy(case)} for case in fixtures()]
        for source, target in [('en', 'el'), ('el', 'en')]:
            pair = source + '-' + target
            try:
                details = m.model_details(source, target)
                report['runtime'][pair] = details
                if (details['model_sha256'] != MODELS[pair] or details['ctranslate2'] != '4.9.1'
                        or details['sentencepiece'] != '0.2.1' or details['settings']['intra_threads'] != 4):
                    raise ValueError('Pinned runtime or model differs.')
                engine, tokenizer, decoder = m._load_model(pair, str(m.cache_root()), m._threads())
                try:
                    for record in report['cases']:
                        if record['fixture']['source_language'] != source:
                            continue
                        rows = deepcopy(record['fixture']['segments'])
                        try:
                            result, plan = contextual_translate(rows, source, engine, tokenizer, decoder)
                            record.update(result=result, plan=plan, source_unchanged=rows == record['fixture']['segments'])
                            record['metadata_unchanged'] = [{**r, 'text': s['text']} for r, s in zip(result, rows)] == rows
                            try:
                                e._translation_result(rows, result, source, target)
                                record['guard_error'] = None
                            except e.EnhancementError as exc:
                                record['guard_error'] = str(exc)
                        except (m.TranslationError, ValueError, RuntimeError, MemoryError) as exc:
                            record['error'] = str(exc)
                        atomic_checkpoint(output, report)
                finally:
                    del engine, tokenizer, decoder
            finally:
                m.release_model()
                report['phase_releases'].append(m._load_model.cache_info().currsize == 0)
        report['complete'] = len(report['cases']) == 18 and all('result' in r for r in report['cases'])
        report['structural_pass'] = report['complete'] and all(report['phase_releases']) and all(
            r['source_unchanged'] and r['metadata_unchanged'] and not r['guard_error'] for r in report['cases'])
    except Exception as exc:
        report['error'] = f'{type(exc).__name__}: {exc}'
    finally:
        after = resource.getrusage(resource.RUSAGE_SELF)
        report.update(elapsed_seconds=round(time.monotonic() - started, 3),
                      cpu_seconds=round(after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime, 3),
                      peak_rss_kib=after.ru_maxrss)
        atomic_checkpoint(output, report)
    return 0 if report.get('structural_pass') else 1


class Characters:
    def encode(self, text, out_type=str):
        return list(text)


def test_context_keeps_adjacent_sentences_but_not_paragraphs_or_quotes():
    text = 'Η Άννα μίλησε. Δεν πούλησε τίποτα.\n\nΕίπε «Όχι. Περίμενε.» Μετά έφυγε.'
    plan = list(context_units(text, 'el', Characters()))
    assert ''.join(unit for _, unit in plan) == text
    assert plan == [(True, 'Η Άννα μίλησε. Δεν πούλησε τίποτα.'), (False, '\n\n'),
                    (True, 'Είπε '), (False, '«'), (True, 'Όχι. Περίμενε.'), (False, '»'),
                    (True, ' Μετά έφυγε.')]


def test_all_exposed_sources_are_preserved_with_token_bounds(monkeypatch):
    monkeypatch.setattr(m, 'MAX_SOURCE_TOKENS', 41)
    corpus = fixtures()
    assert len(corpus) == 18
    for case in corpus:
        for row in case['segments']:
            plan = list(context_units(row['text'], case['source_language'], Characters()))
            assert ''.join(unit for _, unit in plan) == row['text']
            assert all(len(unit.strip()) <= 41 for flag, unit in plan if flag)


def test_context_translation_preserves_metadata_and_literals(monkeypatch):
    calls = []
    def fake(engine, tokenizer, decoder, texts):
        calls.extend(texts)
        return ['T:' + text for text in texts]
    monkeypatch.setattr(m, '_translate_batch', fake)
    rows = [{'text': '  One. Two.\r\n\r\n“Three.” ', 'start': 0, 'end': 10, 'speaker': 'A'},
            {'text': 'Four.', 'start': 10, 'end': 12, 'speaker': 'B'}, {'text': ' \n'}]
    before = deepcopy(rows)
    out, plans = contextual_translate(rows, 'en', None, Characters(), None)
    assert calls == ['One. Two.', 'Three.', 'Four.']
    assert rows == before
    assert out == [{**rows[0], 'text': '  T:One. Two.\r\n\r\n“T:Three.” '},
                   {**rows[1], 'text': 'T:Four.'}, rows[2]]
    assert len(plans) == 3


def test_failure_preserves_source(monkeypatch):
    import pytest
    def fail(*args):
        raise m.TranslationError('native failure')
    monkeypatch.setattr(m, '_translate_batch', fail)
    rows = [{'text': 'One. Two.', 'speaker': 'A'}]
    before = deepcopy(rows)
    with pytest.raises(m.TranslationError, match='native failure'):
        contextual_translate(rows, 'en', None, Characters(), None)
    assert rows == before


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    raise SystemExit(run(parser.parse_args().output))
