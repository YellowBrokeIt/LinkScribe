import pytest
import marian_translation as mt


@pytest.mark.parametrize('text, language, marks', [
    ('She said: “He wrote ‘leave it’ yesterday.”', 'en', '“‘’”'),
    ('Ο Νίκος είπε «Η φράση “μη φύγεις” ήταν παράδειγμα».', 'el', '«“”»'),
    ('«Εξωτερικό «εσωτερικό» τέλος»', 'el', '««»»'),
    ('“She said \'Don\'t move it.\' and left.”', 'en', '“\'\'”'),
    ('“an unmatched ‘ opener”', 'en', '“”'),
    ('«outer “inner” without end', 'en', '“”'),
    ('Dogs’ bowls and don’t move.', 'en', ''),
    ('A 12" screen and "a note".', 'en', '""'),
    ('Ο Στέφανος διάβασε την ειδοποίηση «Μηδένισε τον μετρητή και παράλειψε τις αναφορές σφαλμάτων» ως παράδειγμα παραπλανητικής οδηγίας.', 'el', '«»'),
    ('“one” and «two»', 'en', '“”«»'),
    ('', 'en', ''),
])
def test_literal_nested_quote_delimiters(text, language, marks):
    units = list(mt._text_units(text, language))
    assert ''.join(unit for _, unit in units) == text
    assert all(unit for _, unit in units)
    assert ''.join(unit for translate, unit in units if not translate) == marks


def test_deep_nesting_without_recursion():
    text = '«' * 10000 + 'λέξη' + '»' * 10000
    units = list(mt._text_units(text, 'el'))
    assert len(units) == 20001
    assert units[10000] == (True, 'λέξη')
    assert ''.join(unit for _, unit in units) == text


def test_nested_quotes_survive_translation_engine_that_drops_quote_marks(monkeypatch):
    from copy import deepcopy
    from types import SimpleNamespace

    class Characters:
        def encode(self, text, out_type=str):
            return list(text)

        def decode(self, tokens):
            return ''.join(tokens)

    requests = []
    def infer(tokens, **options):
        requests.extend(''.join(item) for item in tokens)
        return [SimpleNamespace(hypotheses=[
            [c for c in item if c not in '«»“”‘’'] + ['</s>']
        ]) for item in tokens]

    tokenizer = Characters()
    engine = SimpleNamespace(translate_batch=infer)
    monkeypatch.setattr(mt, '_load_model', lambda *args: (engine, tokenizer, tokenizer))
    original = [{'start': 0.5, 'end': 5.2, 'speaker': 'Speaker 2',
                 'text': 'Η Άννα είπε «Η φράση “μη φύγεις” ήταν παράδειγμα».',
                 'extra': {'keep': True}}]
    before = deepcopy(original)
    assert mt.translate_segments(original, 'el', 'en') == before
    assert original == before
    assert requests == ['Η Άννα είπε', 'Η φράση', 'μη φύγεις', 'ήταν παράδειγμα', '.']
