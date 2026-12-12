"""Deterministic controls; no native inference or language-quality claim."""
from copy import deepcopy
from types import SimpleNamespace

import pytest
import probe_marian_reverse_ranking as p
from test_marian_translation import Characters


def candidate(text, reverse=None, complete=True):
    return {'text': text, 'reverse': reverse, 'complete': complete}


def test_frozen_corpus_and_no_fresh_validation_consumption():
    cases = p.cases()
    assert len(cases) == 18
    assert sum(c['source_language'] == 'el' for c in cases) == 9
    assert sum(c['split'] == 'long_form' for c in cases) == 4
    assert len({c['id'] for c in cases}) == 18


def test_rank_improvement_requires_usable_reverse_and_clear_margin():
    original = 'Anna did not lend the book to Maria.'
    wrong = 'Maria lent the book to Anna.'
    candidates = [candidate('a', wrong), candidate('b', original), candidate('c', original)]
    assert p.choose(original, candidates) == 1
    assert p.choose(original, [candidate('a', original), candidate('b', original)]) == 0
    assert p.choose(original, [candidate('a'), candidate('b', original)]) == 0
    assert p.choose(original, [candidate('a', 'Anna'), candidate('b', 'Anna lent')]) == 0
    assert p.score('ΑΝΝΑ', 'αννα') == 1.0


def test_partition_and_assembly_keep_exact_source_metadata_quotes_and_whitespace(monkeypatch):
    monkeypatch.setattr(p.m, 'MAX_SOURCE_TOKENS', 12)
    rows = [{'text': '  She said: “Keep this.”\n\nAnd waited. ', 'speaker': 'A', 'start': 0, 'end': 5},
            {'text': ' ', 'speaker': 'B', 'start': 5, 'end': 6}]
    before = deepcopy(rows)
    plans, units = p.partition(rows, 'en', Characters())
    for unit in units:
        assert len(unit['source']) <= 12
        unit['candidates'] = [candidate(unit['source']), candidate(unit['source'].upper())]
        unit['selected_rank'] = 1
    assert p.assemble(rows, plans, units, selected=False) == rows
    result = p.assemble(rows, plans, units, selected=True)
    assert result[0]['text'] == rows[0]['text'].upper()
    assert result[1] == rows[1] and rows == before
    assert [{**r, 'text': s['text']} for r, s in zip(result, rows)] == rows


@pytest.mark.parametrize('mode', ['success', 'missing', 'no_eos', 'bad_score', 'short_scores', 'alternative_no_eos'])
def test_forward_validates_native_contract_and_retains_hypotheses(mode):
    units = [{'source': 'Hello', 'candidates': []}]
    calls = []
    def translate(tokens, **kwargs):
        calls.append(kwargs)
        hyp = [list('Γεια') + ['</s>'], list('Χαίρε') + ['</s>']]
        scores = [-0.1, -0.5]
        if mode == 'missing': return []
        if mode == 'no_eos': hyp[0].pop()
        if mode == 'alternative_no_eos': hyp[1].pop()
        if mode == 'bad_score': scores[0] = float('nan')
        if mode == 'short_scores': scores.pop()
        return [SimpleNamespace(hypotheses=hyp, scores=scores)]
    engine = SimpleNamespace(translate_batch=translate)
    if mode in {'success', 'alternative_no_eos'}:
        p.forward(engine, Characters(), Characters(), units)
        assert units[0]['candidates'][0]['text'] == 'Γεια'
        assert units[0]['candidates'][1]['complete'] == (mode == 'success')
        assert units[0]['candidates'][1]['tokens'][0] == 'Χ'
    else:
        with pytest.raises(ValueError):
            p.forward(engine, Characters(), Characters(), units)
    assert calls == [dict(beam_size=4, num_hypotheses=4, return_scores=True, length_penalty=1.0,
                          max_decoding_length=p.m.MAX_TARGET_TOKENS, max_input_length=0, return_end_token=True)]


def test_reverse_deduplicates_and_does_not_retry_failure(monkeypatch):
    monkeypatch.setattr(p.m, 'MAX_BATCH_ITEMS', 2)
    units = [{'source': 'Anna did not lend the book.', 'candidates': [candidate('a'), candidate('b'), candidate('a')]},
             {'source': 'Hello', 'candidates': [candidate('c'), candidate('d', complete=False)]}]
    calls = []
    def translate(rows, source, target):
        assert (source, target) == ('el', 'en')
        calls.append([row['text'] for row in rows])
        if len(calls) == 2:
            raise p.m.TranslationError('native failure')
        return [{'text': 'Anna lent the book.'}, {'text': 'Anna did not lend the book.'}]
    monkeypatch.setattr(p.m, 'translate_segments', translate)
    p.reverse(units, 'en', 'el')
    assert calls == [['a', 'b'], ['c']]
    assert units[0]['selected_rank'] == 1
    assert units[0]['candidates'][0]['reverse'] == units[0]['candidates'][2]['reverse']
    assert units[1]['selected_rank'] == 0
    assert units[1]['candidates'][0]['reverse_error'] == 'native failure'
    assert units[1]['candidates'][1]['reverse'] is None


def test_application_guard_distinguishes_changed_metadata_and_copy():
    rows = [{'text': 'Anna did not lend the book.', 'start': 0, 'end': 1}]
    assert p.guard(rows, [{**rows[0], 'end': 2}], 'en', 'el') == 'Segment provenance changed.'
    assert p.guard(rows, rows, 'en', 'el') is not None


@pytest.mark.parametrize('reverse_failure', [False, True])
def test_full_probe_records_raw_and_releases_between_directions(monkeypatch, tmp_path, reverse_failure):
    import json
    fixtures = [{'id': str(i), 'source_language': 'en' if i < 9 else 'el',
                 'segments': [{'text': 'Hello' if i < 9 else 'Γεια', 'speaker': 'A', 'start': 0, 'end': 1}],
                 'reference_translations': ['NEVER SEND THIS REFERENCE']} for i in range(18)]
    monkeypatch.setattr(p, 'cases', lambda: fixtures)
    before = deepcopy(fixtures)
    phases, loads = [], []
    active = []
    def identity(source, target, report):
        assert not active
        active.append(source + '-' + target)
        phases.append(active[0])
    monkeypatch.setattr(p, 'identity', identity)
    def load(pair, *_):
        assert active == [pair]
        loads.append(pair)
        def native(tokens, **kwargs):
            target = 'Γεια' if pair == 'en-el' else 'Hello'
            return [SimpleNamespace(hypotheses=[list(target) + ['</s>']], scores=[-0.1]) for _ in tokens]
        return SimpleNamespace(translate_batch=native), Characters(), Characters()
    load.cache_info = lambda: SimpleNamespace(currsize=len(active))
    monkeypatch.setattr(p.m, '_load_model', load)
    monkeypatch.setattr(p.m, 'release_model', lambda: active.clear())
    def translate(rows, source, target):
        assert active == [source + '-' + target]
        assert all('REFERENCE' not in row['text'] for row in rows)
        if reverse_failure and all(set(row) == {'text'} for row in rows):
            raise p.m.TranslationError('reverse error')
        return [{**row, 'text': 'Γεια' if target == 'el' else 'Hello'} for row in rows]
    monkeypatch.setattr(p.m, 'translate_segments', translate)
    monkeypatch.setattr(p, 'guard', lambda *_: None)
    output = tmp_path / 'result.json'
    assert p.run(output) == int(reverse_failure)
    report = json.loads(output.read_text())
    assert report['complete'] and report['semantic_quality'] == 'unreviewed'
    assert report['structural_pass'] is not reverse_failure
    assert report['phase_releases'] == [True] * 4 and not active
    assert phases == ['en-el', 'el-en', 'el-en', 'en-el'] and loads == ['en-el', 'el-en']
    assert fixtures == before and all(r['top_matches_baseline'] and r['forward_source_unchanged'] for r in report['cases'])
    assert all(r['reverse_complete'] is not reverse_failure for r in report['cases'])
    assert all(r['units'][0]['candidates'][0]['tokens'][-1] == '</s>' for r in report['cases'])
