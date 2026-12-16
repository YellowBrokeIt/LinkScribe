"""Conservative one-pass fallback for observed context-window loss."""
from types import SimpleNamespace

import pytest
import marian_translation as mt


class Tokens:
    def encode(self, text, out_type=str):
        return list(text)

    def decode(self, tokens):
        return ''.join(tokens)


def engine(monkeypatch, replies, calls):
    tokenizer = Tokens()
    def infer(tokens, **kwargs):
        assert kwargs['max_input_length'] == 0
        assert kwargs['return_end_token'] is True
        texts = [''.join(t) for t in tokens]
        calls.append(texts)
        return [SimpleNamespace(hypotheses=[list(replies[t]) + ['</s>']]) for t in texts]
    native = SimpleNamespace(translate_batch=infer)
    monkeypatch.setattr(mt, '_load_model', lambda *args: (native, tokenizer, tokenizer))
    return native, tokenizer


@pytest.mark.parametrize('bad', ['Δεύτερη.', 'Πρώτη.Δεύτερη.', 'Πρώτη και δεύτερη.'])
def test_fallback_restores_two_constituents_and_leaves_other_groups(monkeypatch, bad):
    calls = []
    native, tok = engine(monkeypatch, {'First.': 'Πρώτη.', 'Second.': 'Δεύτερη.'}, calls)
    originals = ['First. Second.', 'Third. Fourth.', 'Single.']
    translated = [bad, 'Τρίτη. Τέταρτη.', 'Μόνο.']
    result = mt._recover_context_omissions(native, tok, tok, originals, translated)
    assert result == ['Πρώτη. Δεύτερη.', 'Τρίτη. Τέταρτη.', 'Μόνο.']
    assert calls == [['First.', 'Second.']]
    assert translated[0] == bad


def test_group_fallback_is_bounded_and_never_recursive(monkeypatch):
    calls = []
    monkeypatch.setattr(mt, 'MAX_BATCH_ITEMS', 2)
    native, tok = engine(monkeypatch, {f'{x}.': f'{x}.' for x in ['One', 'Two', 'Three', 'Four', 'Five', 'Six']}, calls)
    assert mt._recover_context_omissions(native, tok, tok,
        ['One. Two. Three.', 'Four. Five. Six.'], ['Lost.', 'Lost.']) == ['One. Two. Three.', 'Four. Five. Six.']
    assert calls == [['One.', 'Two.'], ['Three.', 'Four.'], ['Five.', 'Six.']]


def test_whole_application_trial_preserves_metadata_and_whitespace(monkeypatch):
    monkeypatch.setenv('LINKSCRIBE_MARIAN_CONTEXT_TRIAL', '2')
    calls = []
    engine(monkeypatch, {'First. Second.': 'Δεύτερη.', 'First.': 'Πρώτη.', 'Second.': 'Δεύτερη.', 'Third.': 'Τρίτη.'}, calls)
    source = [{'text': '  First. Second.\n\nThird. ', 'start': 0, 'end': 10, 'speaker': 'A'}]
    result = mt.translate_segments(source, 'en', 'el')
    assert result == [{**source[0], 'text': '  Πρώτη. Δεύτερη.\n\nΤρίτη. '}]
    assert source[0]['text'] == '  First. Second.\n\nThird. '
    assert calls == [['First. Second.', 'Third.'], ['First.', 'Second.']]


def test_invalid_fallback_response_fails_closed(monkeypatch):
    tok = Tokens()
    calls = []
    def infer(tokens, **kwargs):
        calls.extend(tokens)
        return [SimpleNamespace(hypotheses=[['incomplete']]) for _ in tokens]
    with pytest.raises(mt.TranslationError, match='incomplete'):
        mt._recover_context_omissions(SimpleNamespace(translate_batch=infer), tok, tok,
                                      ['One. Two.'], ['Lost.'])
    assert len(calls) == 2


def test_default_path_does_not_invoke_trial_recovery(monkeypatch):
    monkeypatch.delenv('LINKSCRIBE_MARIAN_CONTEXT_TRIAL', raising=False)
    calls = []
    engine(monkeypatch, {'First.': 'Πρώτη.', 'Second.': 'Δεύτερη.'}, calls)
    monkeypatch.setattr(mt, '_recover_context_omissions', lambda *args: pytest.fail('default invoked trial recovery'))
    assert mt.translate_segments([{'text': 'First. Second.'}], 'en', 'el') == [{'text': 'Πρώτη. Δεύτερη.'}]
    assert calls == [['First.', 'Second.']]
