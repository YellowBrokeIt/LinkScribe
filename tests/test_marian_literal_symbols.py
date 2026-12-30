"""Literal layout must not depend on a speech-language model's availability."""
from copy import deepcopy
from types import SimpleNamespace

import pytest
import marian_translation as mt


@pytest.mark.parametrize('text', ['… — !!!', '€ / $ / ₿', '🔊 🎤', '⚠️', '👩\u200d💻', '«…»\n\n—'])
@pytest.mark.parametrize('source,target', [('en','el'), ('el','en')])
def test_literal_only_never_loads_translation_model(monkeypatch, text, source, target):
    def unavailable(*args):
        raise mt.TranslationError('Model not installed')
    monkeypatch.setattr(mt, '_load_model', unavailable)
    original = [{'text': text, 'start': 1.0, 'end': 3.0, 'speaker': 'Speaker 1'}]
    before = deepcopy(original)
    result = mt.translate_segments(original, source, target)
    assert result == before and original == before and result[0] is not original[0]


@pytest.mark.parametrize('source,target,words', [('en','el','Keep the recording.'), ('el','en','Κράτησε την ηχογράφηση.')])
def test_literal_units_do_not_enter_native_requests(monkeypatch, source, target, words):
    requests, loads = [], []
    class Tokens:
        def encode(self, text, out_type=str): return list(text)
        def decode(self, tokens): return ''.join(tokens)
    def infer(items, **kwargs):
        requests.extend(''.join(i) for i in items)
        return [SimpleNamespace(hypotheses=[list('translated') + ['</s>']]) for _ in items]
    def load(*args):
        loads.append(args)
        return SimpleNamespace(translate_batch=infer), Tokens(), Tokens()
    monkeypatch.setattr(mt, '_load_model', load)
    original = [{'text': '🔊\n\n' + words + '\n\n₿'}, {'text': '⚠️'}, {'text': words}]
    before = deepcopy(original)
    output = mt.translate_segments(original, source, target)
    assert requests == [words, words] and len(loads) == 1
    assert output == [{'text':'🔊\n\ntranslated\n\n₿'}, {'text':'⚠️'}, {'text':'translated'}]
    assert original == before


def test_letters_and_quantities_still_require_model(monkeypatch):
    def unavailable(*args): raise mt.TranslationError('Model not installed')
    monkeypatch.setattr(mt, '_load_model', unavailable)
    for value in ('₿ 2', '🎤 recorder', 'Μαρία', '2️⃣'):
        with pytest.raises(mt.TranslationError, match='Model not installed'):
            mt.translate_segments([{'text':value}], 'en', 'el')


def test_literal_only_keeps_language_admission_and_saved_segment_limit(monkeypatch):
    monkeypatch.setattr(mt, '_load_model', lambda *args: pytest.fail('unnecessary model load'))
    with pytest.raises(mt.TranslationError, match='English to Greek'):
        mt.translate_segments([{'text':'🎤'}], 'fr', 'el')
    with pytest.raises(mt.TranslationError, match='saved transcript segment limit'):
        mt.translate_segments([{'text':'₿' * 25001}], 'en', 'el')
