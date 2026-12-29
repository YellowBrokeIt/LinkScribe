"""Bound tokenizer work while preserving the original fragment contract."""
import pytest
import marian_translation as mt


class CountingCharacters:
    def __init__(self):
        self.characters = 0
        self.longest = 0

    def encode(self, text, out_type=str):
        self.characters += len(text)
        self.longest = max(self.longest, len(text))
        return list(text)


@pytest.mark.parametrize('text', [
    'α' * 25000,
    ('word words λέξη λέξεις ' * 1200)[:25000],
    ('word word. λέξη λέξη; ' * 1200)[:25000],
])
def test_dense_long_fragment_probe_work_is_bounded(text):
    tokenizer = CountingCharacters()
    parts = list(mt._fragments(text, tokenizer))
    assert ''.join(parts) == text
    assert all(0 < len(part) <= mt.MAX_SOURCE_TOKENS for part in parts)
    assert tokenizer.longest <= 2 * mt.MAX_SOURCE_TOKENS
    assert tokenizer.characters <= 20 * len(text)


@pytest.mark.parametrize('text', ['', 'a', 'α β. γ δ;', 'a' * 128, 'a' * 129,
                                  'a' * 127 + ' ' + 'b' * 128])
def test_boundary_roundtrip(text):
    parts = list(mt._fragments(text, CountingCharacters()))
    assert ''.join(parts) == text
    assert all(0 < len(part) <= mt.MAX_SOURCE_TOKENS for part in parts)


def test_compressible_text_can_expand_probe_to_complete_unit():
    class Compressed:
        def encode(self, text, out_type=str):
            return ['x'] if text else []
    text = 'α ' * 12000
    assert list(mt._fragments(text, Compressed())) == [text]


def test_nonmonotone_tokenizer_never_emits_an_over_budget_fragment(monkeypatch):
    monkeypatch.setattr(mt, 'MAX_SOURCE_TOKENS', 4)
    class Nonmonotone:
        def encode(self, text, out_type=str):
            return list(text) if len(text) != 4 else list(text) * 2
    tokenizer = Nonmonotone()
    text = 'αbc def γhi jkl'
    parts = list(mt._fragments(text, tokenizer))
    assert ''.join(parts) == text
    assert all(0 < len(tokenizer.encode(part)) <= 4 for part in parts)
