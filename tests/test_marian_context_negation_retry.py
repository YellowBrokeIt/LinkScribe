"""Replay the actual omission and exercise synthetic bounded alternatives.

The first source/output pair comes from run 50901905026, artifact 17481502015.
Only the first response is retained native output; alternatives here are mocks.
"""
from copy import deepcopy
from types import SimpleNamespace

import pytest
import marian_translation as mt

SOURCE = ('Η Νεφέλη διόρθωσε μια λέξη στο κείμενο απομαγνητοφώνησης του μαθήματος κεραμικής. '
          'Δεν άλλαξε την ηχογράφηση.')
FIRST = 'Nefeli corrected a word in the transcription text of the pottery course.'
GOOD = FIRST + ' She did not change the recording.'


class Tokenizer:
    def encode(self, text, out_type=str):
        # Synthetic reversible tokens; not native tokenizer verification.
        return text.split(' ')

    def decode(self, tokens):
        return ' '.join(tokens)


def install(monkeypatch, alternatives, first=FIRST):
    calls = []
    tokenizer = Tokenizer()

    def infer(tokens, **options):
        calls.append((deepcopy(tokens), dict(options)))
        if 'num_hypotheses' not in options:
            return [SimpleNamespace(hypotheses=[first.split(' ') + ['</s>']]) for _ in tokens]
        return [SimpleNamespace(hypotheses=alternatives)]

    engine = SimpleNamespace(translate_batch=infer)
    monkeypatch.setattr(mt, '_load_model', lambda *args: (engine, tokenizer, tokenizer))
    return calls


def hyp(text):
    return text.split(' ') + ['</s>']


def test_retained_native_omission_retries_without_modifying_input(monkeypatch):
    calls = install(monkeypatch, [hyp(FIRST), hyp('Nefeli did not correct a word.'), hyp(GOOD)])
    source = [{'start': .75, 'end': 8.0, 'speaker': 'Speaker 6', 'text': '  ' + SOURCE + '  '}]
    before = deepcopy(source)
    result = mt.translate_segments(source, 'el', 'en')
    assert result == [{**source[0], 'text': '  ' + GOOD + '  '}]
    assert source == before
    assert len(calls) == 2
    assert calls[0][0] == calls[1][0] == [SOURCE.split(' ')]
    assert calls[1][1] == {**calls[0][1], 'num_hypotheses': 4,
                           'target_prefix': [FIRST.split(' ')]}
    assert calls[1][1]['max_input_length'] == 0
    assert calls[1][1]['max_decoding_length'] == mt.MAX_TARGET_TOKENS
    assert calls[1][1]['return_end_token'] is True


@pytest.mark.parametrize('alternatives', [[], [hyp(FIRST)], [hyp('Nefeli did not correct a word.')],
    [GOOD.split(' ')], [hyp(FIRST + ' She changed the recording.')],
    [hyp(FIRST + 'some other person did not change the recording.')],
    [hyp(GOOD + ' ' + 'x ' * mt.MAX_TARGET_TOKENS)],
    [hyp(FIRST)] * 4 + [hyp(GOOD)]])
def test_unusable_alternatives_fail_closed_without_mutation(monkeypatch, alternatives):
    calls = install(monkeypatch, alternatives)
    source = [{'start': .75, 'end': 8.0, 'text': SOURCE}]
    before = deepcopy(source)
    with pytest.raises(mt.TranslationError, match='explicit negation'):
        mt.translate_segments(source, 'el', 'en')
    assert source == before
    assert len(calls) == 2


@pytest.mark.parametrize('first', [GOOD, FIRST.rstrip('.') + '; she didn’t change the recording.',
    FIRST + ' She refused to change the recording.'])
def test_complete_negative_output_not_retried(monkeypatch, first):
    calls = install(monkeypatch, [], first=first)
    result = mt.translate_segments([{'text': SOURCE}], 'el', 'en')
    assert result[0]['text'] == first
    assert len(calls) == 1


@pytest.mark.parametrize('original,source,target', [
    ('Η Μαρία δεν μίλησε. Δεν απάντησε.', 'el', 'en'),
    ('Η Μαρία μίλησε. Έγραψε ένα μήνυμα.', 'el', 'en'),
    ('Η Μαρία μίλησε. Δεν απάντησε.', 'en', 'el'),
    ('Η Μαρία μίλησε.', 'el', 'en'),
    ('Η Μαρία μίλησε. Ο Πέτρος δεν απάντησε.', 'el', 'en')])
def test_guard_does_not_apply_to_other_inputs(original, source, target):
    assert not mt._negative_context_omission(original, FIRST, source, target)
