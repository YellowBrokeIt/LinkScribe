"""Layout controls for the optional sentence-trained Marian backend."""
from copy import deepcopy
from types import SimpleNamespace

import pytest
import marian_translation as mt


@pytest.mark.parametrize('separator', ['\n\n', '\r\n\r\n', '\n \t\n', '\r\r', '\n\n\n'])
@pytest.mark.parametrize('source,target,heading,body', [
    ('en', 'el', 'Meeting notes', 'Maria returned the recorder.'),
    ('el', 'en', 'Σημειώσεις', 'Η Μαρία επέστρεψε τη συσκευή.'),
])
def test_unpunctuated_heading_does_not_merge_paragraphs(monkeypatch, separator, source, target, heading, body):
    calls = []
    class Tokens:
        def encode(self, text, out_type=str): return list(text)
        def decode(self, tokens): return ''.join(tokens)
    def infer(items, **kwargs):
        calls.extend(''.join(i) for i in items)
        return [SimpleNamespace(hypotheses=[list(' '.join(''.join(i).split())) + ['</s>']]) for i in items]
    t = Tokens()
    monkeypatch.setattr(mt, '_load_model', lambda *args: (SimpleNamespace(translate_batch=infer), t, t))
    original = [{'text': heading + separator + body, 'start': 3, 'end': 6, 'speaker': 'A'}]
    snapshot = deepcopy(original)
    assert mt.translate_segments(original, source, target) == snapshot
    assert original == snapshot
    assert calls == [heading, body]


def test_literal_punctuation_between_quoted_units_never_enters_model(monkeypatch):
    calls = []
    class Tokens:
        def encode(self, text, out_type=str): return list(text)
        def decode(self, tokens): return ''.join(tokens)
    def infer(items, **kwargs):
        calls.extend(''.join(i) for i in items)
        return [SimpleNamespace(hypotheses=[list(''.join(i) if any(c.isalnum() for c in i) else 'invented') + ['</s>']]) for i in items]
    t = Tokens()
    monkeypatch.setattr(mt, '_load_model', lambda *args: (SimpleNamespace(translate_batch=infer), t, t))
    original = [{'text': '«πρώτο» — «δεύτερο».', 'speaker': 'A'}]
    assert mt.translate_segments(original, 'el', 'en') == original
    assert calls == ['πρώτο', 'δεύτερο']


def test_single_linebreak_not_forced_into_paragraph_boundary():
    for newline in ['\n', '\r\n', '\r']:
        text = 'wrapped' + newline + 'sentence'
        assert list(mt._text_units(text, 'en')) == [(True, text)]
