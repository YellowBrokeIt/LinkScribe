"""Replay native hypotheses retained from run 50923214370 (not fresh inference)."""
from types import SimpleNamespace
import pytest
import marian_translation as mt

SOURCE = ('Η Νεφέλη διόρθωσε μια λέξη στο κείμενο απομαγνητοφώνησης του μαθήματος κεραμικής. '
          'Δεν άλλαξε την ηχογράφηση.')
FIRST = 'Nefeli corrected a word in the transcription text of the pottery course.'
GOOD = FIRST + ' She did not change the recording.'
SOURCE_TOKENS = '▁Η ▁Νε φ έλη ▁δι ό ρθω σε ▁μια ▁λέξη ▁στο ▁κείμενο ▁απο μαγ ν ητο φώνησ ης ▁του ▁μαθήματος ▁ κεραμ ικής . ▁Δεν ▁άλλαξε ▁την ▁ηχογράφησ η .'.split()
PREFIX = '▁Ne fel i ▁corrected ▁a ▁word ▁in ▁the ▁transcript ion ▁text ▁of ▁the ▁pottery ▁course .'.split()
UNCONSTRAINED = [PREFIX + ['</s>'],
                 PREFIX[:-3] + ['▁ceramic', 's', '▁course', '.', '</s>'],
                 PREFIX[:-2] + ['▁lesson', '.', '</s>'],
                 PREFIX[:-3] + ['▁ceramic', 's', '▁lesson', '.', '</s>']]
CONSTRAINED = [PREFIX + ['</s>']] + [
    PREFIX + [actor, '▁did', '▁not', '▁change', '▁the', '▁recording', '.', '</s>']
    for actor in ('▁She', '▁she', '▁It')]


class Tokenizer:
    def encode(self, text, out_type=str):
        assert out_type is str
        return list({SOURCE: SOURCE_TOKENS, FIRST: PREFIX}[text])

    def decode(self, tokens):
        return ''.join(tokens).replace('▁', ' ').strip()


def test_native_hypothesis_replay():
    calls = []
    def infer(tokens, **options):
        calls.append((tokens, options))
        candidates = CONSTRAINED if 'target_prefix' in options else UNCONSTRAINED
        return [SimpleNamespace(hypotheses=candidates)]
    tokenizer = Tokenizer()
    result = mt._translate_batch(SimpleNamespace(translate_batch=infer), tokenizer, tokenizer,
                                 [SOURCE], continuation_prefix=FIRST)
    assert result == [GOOD]
    assert calls == [([SOURCE_TOKENS], dict(beam_size=4, length_penalty=1.0,
        max_decoding_length=mt.MAX_TARGET_TOKENS, max_input_length=0, return_end_token=True,
        num_hypotheses=4, target_prefix=[PREFIX]))]


@pytest.mark.parametrize('bad_prefix', [[], ['x'] * mt.MAX_TARGET_TOKENS])
def test_invalid_prefix_does_not_invoke_native_engine(bad_prefix):
    class BadTarget(Tokenizer):
        def encode(self, text, out_type=str):
            return bad_prefix
    def infer(*args, **kwargs):
        pytest.fail('invalid prefix reached native engine')
    with pytest.raises(mt.TranslationError, match='prefix'):
        mt._translate_batch(SimpleNamespace(translate_batch=infer), Tokenizer(), BadTarget(),
                            [SOURCE], continuation_prefix=FIRST)


@pytest.mark.parametrize('hypotheses', [[], [CONSTRAINED[0]], [CONSTRAINED[1][:-1]],
    [['Nefeli corrected a word in the transcription text of the pottery course.',
      '▁She', '▁did', '▁not', '▁change', '▁the', '▁recording', '.', '</s>']],
    [CONSTRAINED[0]] * 4 + [CONSTRAINED[1]]])
def test_invalid_or_unbound_completion_rejected(hypotheses):
    def infer(tokens, **options):
        return [SimpleNamespace(hypotheses=hypotheses)]
    with pytest.raises(mt.TranslationError, match='explicit negation'):
        mt._translate_batch(SimpleNamespace(translate_batch=infer), Tokenizer(), Tokenizer(),
                            [SOURCE], continuation_prefix=FIRST)
