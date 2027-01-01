"""Canonical Unicode spelling must not change source quotation boundaries."""
import unicodedata
from types import SimpleNamespace

import pytest
import marian_translation as mt


@pytest.mark.parametrize('text,source', [
    ("Café's label says 'open today'.", 'en'),
    ("‘Café’s label’ was shown.", 'en'),
    ('He said ‘Café’s sign says “open”’. Then left.', 'en'),
    ('Η Μαρία είπε «το café’s label είναι εδώ».', 'el'),
    ("Το όνομα είναι Ζωή's. 'Εντάξει'.", 'el'),
    ('É. Papas wrote it.', 'en'),
    ('Ά. Παπάς το έγραψε.', 'el'),
    ('É. A. Papas wrote it. Next sentence.', 'en'),
])
def test_canonical_unicode_units_preserve_original(text, source):
    composed = unicodedata.normalize('NFC', text)
    decomposed = unicodedata.normalize('NFD', text)
    expected = list(mt._text_units(composed, source))
    actual = list(mt._text_units(decomposed, source))
    assert ''.join(unit for _, unit in actual) == decomposed
    assert [(translate, unicodedata.normalize('NFC', unit)) for translate, unit in actual] == expected


@pytest.mark.parametrize('text,source,requests', [
    ("Cafe\u0301's label says 'open today'.", 'en', ["Cafe\u0301's label says", 'open today']),
    ('He said ‘Cafe\u0301’s sign says “open”’. Then left.', 'en', ['He said', 'Cafe\u0301’s sign says', 'open', 'Then left.']),
    ('Α\u0301. Παπάς το έγραψε.', 'el', ['Α\u0301. Παπάς το έγραψε.']),
])
def test_translation_requests_keep_combining_word_and_initials(monkeypatch, text, source, requests):
    class Tokenizer:
        def encode(self, value, *, out_type):
            assert out_type is str
            return list(value)
        def decode(self, tokens):
            return ''.join(tokens)
    seen = []
    class Engine:
        def translate_batch(self, tokens, **kwargs):
            seen.extend(''.join(row) for row in tokens)
            return [SimpleNamespace(hypotheses=[row + ['</s>']]) for row in tokens]
    monkeypatch.setattr(mt, '_load_model', lambda *args: (Engine(), Tokenizer(), Tokenizer()))
    source_row = {'start': 0.0, 'end': 5.0, 'speaker': 'Speaker 1', 'text': text}
    target = 'el' if source == 'en' else 'en'
    assert mt.translate_segments([source_row], source, target) == [source_row]
    assert seen == requests


@pytest.mark.parametrize('text,expected', [
    ('a\u0301', [(True, 'a\u0301')]),
    ('◌\u0301\'word\'', [(True, '◌\u0301'), (False, "'"), (True, 'word'), (False, "'")]),
    ('\u0301\'word\'', [(True, '\u0301'), (False, "'"), (True, 'word'), (False, "'")]),
    ('Unmatched apostrophe at end\u0301’', [(True, 'Unmatched apostrophe at end\u0301’')]),
    ('A. Name wrote. Next.', [(True, 'A. Name wrote. '), (True, 'Next.')]),
])
def test_nonword_marks_and_existing_quote_behavior(text, expected):
    assert list(mt._text_units(text, 'en')) == expected
