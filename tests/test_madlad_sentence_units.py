"""Deterministic routing checks; native hypotheses must be evaluated separately."""
import json
from pathlib import Path

import pytest
from madlad_sentence_units import sentence_pieces


@pytest.mark.parametrize('source,target,text,expected', [
    ('en', 'el', 'Dr. A. Jones paid €12.50.\n\nOnly 3 agreed.',
     ['Dr. A. Jones paid €12.50.\n\n', 'Only 3 agreed.']),
    ('el', 'en', 'Η Δρ. Μαρία σημείωσε 12.5 ml. Έγινε έλεγχος; Ναι.',
     ['Η Δρ. Μαρία σημείωσε 12.5 ml. ', 'Έγινε έλεγχος; ', 'Ναι.']),
    ('en', 'el', 'Keep the folder; keep the cable.',
     ['Keep the folder; keep the cable.']),
    ('el', 'en', '  ', ['  ']),
    ('en', 'el', '', []),
])
def test_source_punctuation_and_exact_separators(source, target, text, expected):
    calls = []
    marker = object()

    def bounded(tokenizer, sentence, language):
        assert tokenizer is marker and language == target
        calls.append(sentence)
        yield sentence

    actual = list(sentence_pieces(marker, text, source, target, bounded))
    assert actual == expected == calls
    assert ''.join(actual) == text


@pytest.mark.parametrize('case_id', ['long-en-el-community-archive', 'long-el-en-library-meeting'])
def test_long_native_failure_corpus_routes_each_sentence_before_token_limit(case_id):
    corpus = json.loads((Path(__file__).parent / 'fixtures' / 'translation_quality_cases.json').read_text(encoding='utf-8'))
    case = next(c for c in corpus['cases'] if c['id'] == case_id)
    text = case['segments'][0]['text']
    calls = []

    def bounded(tokenizer, sentence, target):
        calls.append(sentence)
        # A controlled bound, not a claim about real tokenization.
        for start in range(0, len(sentence), 80):
            yield sentence[start:start + 80]

    actual = list(sentence_pieces(None, text, case['source_language'], case['target_language'], bounded))
    assert len(calls) > 10
    assert all(len(piece) <= 80 for piece in actual)
    assert ''.join(actual) == ''.join(calls) == text


def test_no_inference_on_unsupported_language():
    def forbidden(*args):
        pytest.fail('Bounded splitter was called for unsupported source.')
    with pytest.raises(ValueError):
        list(sentence_pieces(None, 'text', 'auto', 'el', forbidden))


def test_real_plain_pipeline_keeps_sentence_separators_and_metadata(monkeypatch):
    import enhancements as app
    from madlad_sentence_units import translate_sentence_fragments

    calls = []
    answers = {'Hello.': 'Γεια.', 'Good morning.': 'Καλημέρα.'}

    def translate(core, target):
        assert target == 'el'
        calls.append(core)
        return answers[core]

    def fragment(text, source, target, profile):
        return translate_sentence_fragments(None, text, source, target,
            lambda tok, sentence, lang: iter([sentence]), translate,
            app._append_translation_part)

    monkeypatch.setattr(app, 'translation_backend', lambda: 'ollama')
    monkeypatch.setattr(app, 'translation_profile', lambda: 'madlad-experiment')
    monkeypatch.setattr(app, '_translate_plain_fragment', fragment)
    original = [{'start': 0.0, 'end': 5.0, 'speaker': 'Speaker 2',
                 'text': '  Hello.\n\nGood morning.  '}]
    result = app.translate_segments(original, 'el', 'en')
    assert result == [{**original[0], 'text': '  Γεια.\n\nΚαλημέρα.  '}]
    assert calls == ['Hello.', 'Good morning.']
    assert original[0]['text'] == '  Hello.\n\nGood morning.  '


def test_later_native_failure_does_not_return_partial_translation():
    import enhancements as app
    from madlad_sentence_units import translate_sentence_fragments

    def translate(core, target):
        if core == 'Second.':
            raise app.EnhancementError('Native translation omitted EOS.')
        return 'Πρώτο.'

    with pytest.raises(app.EnhancementError, match='omitted EOS'):
        translate_sentence_fragments(None, 'First. Second.', 'en', 'el',
            lambda tok, sentence, lang: iter([sentence]), translate,
            app._append_translation_part)
