"""Deterministic controls, not evidence of native language quality."""
from copy import deepcopy
from types import SimpleNamespace
import pytest
import probe_marian_context_pair as p


class Chars:
    def encode(self, text, out_type=str):
        return list(text)
    def decode(self, tokens):
        return ''.join(tokens)


def pair():
    source = p.fixture()['segments']
    baseline = [{**source[0], 'text': "I didn't say Anna sold all the books, I said she didn't sell any yesterday."},
                {**source[1], 'text': "Today he can sell one, but that hasn't been decided."}]
    return source, baseline


@pytest.mark.parametrize('forced', [False, True])
def test_exact_prefix_projection(forced, monkeypatch):
    monkeypatch.setattr(p.mt, 'MAX_SOURCE_TOKENS', 512)
    source, baseline = pair()
    before = deepcopy((source, baseline))
    previous = baseline[0]['text']
    corrected = "Today she may sell one, but that hasn't been decided."
    calls = []
    def infer(tokens, **kwargs):
        calls.append((tokens, kwargs))
        return [SimpleNamespace(hypotheses=[list(previous+' '+corrected)+['</s>']])]
    evidence = {}
    result = p.decode_pair(SimpleNamespace(translate_batch=infer), Chars(), Chars(), source, baseline,
                           forced=forced, evidence=evidence)
    assert result == [baseline[0], {**source[1], 'text': corrected}]
    assert (source, baseline) == before
    assert calls[0][0] == [list(p.paired_source(source))]
    assert calls[0][1].get('target_prefix') == ([list(previous)] if forced else None)
    assert calls[0][1]['max_input_length'] == 0
    assert evidence['raw_output'] == previous+' '+corrected


@pytest.mark.parametrize('change', ['speaker','gap','overlap','newline','quote','unfinished','missing','nan'])
def test_context_admission(change):
    source, _ = pair()
    if change == 'speaker': source[1]['speaker'] = 'Speaker 4'
    elif change == 'gap': source[1]['start'] += 2
    elif change == 'overlap': source[1]['start'] -= 1
    elif change == 'newline': source[0]['text'] += '\nOther.'
    elif change == 'quote': source[1]['text'] += ' «άλλο».'
    elif change == 'unfinished': source[0]['text'] = 'Πρόταση χωρίς τέλος'
    elif change == 'missing': source[1].pop('speaker')
    elif change == 'nan': source[1]['end'] = float('nan')
    with pytest.raises(ValueError, match='safely preserve'):
        p.paired_source(source)


@pytest.mark.parametrize('kind', ['changed_prefix','no_boundary','empty','repeat','unfinished','no_eos','oversized','wrong_forced_tokens'])
def test_unsafe_native_projection_rejected(kind, monkeypatch):
    monkeypatch.setattr(p.mt, 'MAX_SOURCE_TOKENS', 512)
    source, baseline = pair()
    prefix = baseline[0]['text']
    output = prefix+' Today she may sell one.'
    if kind == 'changed_prefix': output = 'Anna sold all the books. Today she may sell one.'
    elif kind == 'no_boundary': output = prefix+'Today she may sell one.'
    elif kind == 'empty': output = prefix
    elif kind == 'repeat': output = prefix+' '+prefix
    elif kind == 'unfinished': output = prefix+' Today she may sell'
    elif kind == 'oversized': output = prefix+' '+('x'*p.mt.MAX_TARGET_TOKENS)+'.'
    elif kind == 'wrong_forced_tokens': output = ' '+output
    tokens = list(output)+([] if kind == 'no_eos' else ['</s>'])
    engine = SimpleNamespace(translate_batch=lambda *a, **k: [SimpleNamespace(hypotheses=[tokens])])
    with pytest.raises(ValueError, match='safely preserve'):
        p.decode_pair(engine, Chars(), Chars(), source, baseline, forced=True, evidence={})


def test_token_budget_before_inference(monkeypatch):
    source, baseline = pair()
    monkeypatch.setattr(p.mt, 'MAX_SOURCE_TOKENS', 4)
    engine = SimpleNamespace(translate_batch=lambda *a, **k: pytest.fail('oversized input reached inference'))
    with pytest.raises(ValueError, match='safely preserve'):
        p.decode_pair(engine, Chars(), Chars(), source, baseline, forced=False, evidence={})
