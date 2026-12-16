"""Bounded context window experiment; no change to default translation."""
import copy
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import marian_translation as mt


class Characters:
    def encode(self, text, out_type=str):
        return list(text)

    def decode(self, tokens):
        return ''.join(tokens)


@pytest.mark.parametrize('window,expected', [
    (1, ['First. ', 'Second. ', 'Third. ', 'Fourth.']),
    (2, ['First. Second. ', 'Third. Fourth.']),
    (3, ['First. Second. Third. ', 'Fourth.']),
])
def test_exact_units(window, expected):
    source = 'First. Second. Third. Fourth.'
    units = list(mt._context_trial_units(source, 'en', Characters(), window))
    assert [value for translate, value, quote in units] == expected
    assert ''.join(value for _, value, _ in units) == source


@pytest.mark.parametrize('boundary', ['\n', '\n\n', '  ', '\t', '\r\n', '\u00a0'])
def test_never_crosses_non_single_space_boundary(boundary):
    source = 'One.' + boundary + 'Two. Three.'
    units = list(mt._context_trial_units(source, 'en', Characters(), 3))
    assert units == [(True, 'One.' + boundary, False), (True, 'Two. Three.', False)]


def test_quotes_and_intro_retained():
    source = 'First. One interview included the sentence, "Do not go. Stay right here." Last. End.'
    baseline = list(mt._quote_context_units(source, 'en'))
    units = list(mt._context_trial_units(source, 'en', Characters(), 3))
    assert units[:-1] == baseline[:-2]
    assert units[-1] == (True, ' Last. End.', False)
    assert ''.join(v for _, v, _ in units) == source
    assert any(flag for _, _, flag in units)


def test_token_cap_exact(monkeypatch):
    monkeypatch.setattr(mt, 'MAX_SOURCE_TOKENS', 11)
    units = list(mt._context_trial_units('One. Two. Three.', 'en', Characters(), 3))
    assert units == [(True, 'One. Two. ', False), (True, 'Three.', False)]
    monkeypatch.setattr(mt, 'MAX_SOURCE_TOKENS', 8)
    units = list(mt._context_trial_units('One. Two. Three.', 'en', Characters(), 3))
    assert [v for _, v, _ in units] == ['One. ', 'Two. ', 'Three.']


def test_no_merging_reverse_language_or_audio_imperative():
    source = 'Mute the audio channel. Then act. End.'
    assert list(mt._context_trial_units(source, 'el', Characters(), 3)) == list(mt._quote_context_units(source, 'el'))
    assert [v for _, v, _ in mt._context_trial_units(source, 'en', Characters(), 3)] == ['Mute the audio channel. ', 'Then act. End.']


@pytest.mark.parametrize('raw', ['0', '4', ' 2', 'other', ''])
def test_invalid_window_fails_before_load(monkeypatch, raw):
    monkeypatch.setenv('LINKSCRIBE_MARIAN_CONTEXT_TRIAL', raw)
    monkeypatch.setattr(mt, '_load_model', lambda *args: pytest.fail('loaded before checking mode'))
    with pytest.raises(mt.TranslationError, match='context trial'):
        mt.translate_segments([{'text': 'One. Two.'}], 'en', 'el')
    assert mt._context_window('el', 'en') == 1


@pytest.mark.parametrize('window', [1, 2, 3])
def test_application_path_preserves_source_metadata_and_segments(monkeypatch, window):
    monkeypatch.setenv('LINKSCRIBE_MARIAN_CONTEXT_TRIAL', str(window))
    calls = []
    def infer(tokens, **options):
        calls.extend(''.join(t) for t in tokens)
        assert options['max_input_length'] == 0
        assert options['return_end_token'] is True
        return [SimpleNamespace(hypotheses=[t + ['</s>']]) for t in tokens]
    tok = Characters()
    monkeypatch.setattr(mt, '_load_model', lambda *args: (SimpleNamespace(translate_batch=infer), tok, tok))
    segments = [{'text': 'One. Two. Three.\n\nFour.', 'start': 0, 'end': 5, 'speaker': 'A'},
                {'text': 'Five. Six.', 'start': 5, 'end': 10, 'speaker': 'B'}, {'text': '  '}]
    original = copy.deepcopy(segments)
    assert mt.translate_segments(segments, 'en', 'el') == original == segments
    assert calls == {1: ['One.', 'Two.', 'Three.', 'Four.', 'Five.', 'Six.'],
                     2: ['One. Two.', 'Three.', 'Four.', 'Five. Six.'],
                     3: ['One. Two. Three.', 'Four.', 'Five. Six.']}[window]


def test_default_is_unchanged(monkeypatch):
    monkeypatch.delenv('LINKSCRIBE_MARIAN_CONTEXT_TRIAL', raising=False)
    assert mt._context_window('en', 'el') == 1
    assert mt._context_window('el', 'en') == 1


def test_actual_exposed_source_windows_are_included_without_text_loss():
    corpus = json.loads((Path(__file__).parent / 'fixtures/translation_quality_cases.json').read_text())
    cases = corpus['cases'] if isinstance(corpus, dict) else corpus
    text = next(c for c in cases if c['id'] == 'long-en-el-community-archive')['segments'][0]['text']
    class Words:
        def encode(self, text, out_type=str):
            return text.split()
    units = list(mt._context_trial_units(text, 'en', Words(), 3))
    assert ''.join(v for _, v, _ in units) == text
    assert any('Nikos brought the microphones' in v and 'He copied the original files' in v for _, v, _ in units)
    assert any('language model received transcript text' in v and 'group had disabled outside network access' in v for _, v, _ in units)
    assert all(len(Words().encode(v)) <= mt.MAX_SOURCE_TOKENS for _, v, _ in units)
