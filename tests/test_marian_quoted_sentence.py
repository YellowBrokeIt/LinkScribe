"""Exposed native quotation-introduction regression, not semantic approval."""
from copy import deepcopy
from types import SimpleNamespace

import pytest
import enhancements as ai
import marian_translation as mt

INTRO = "One interview included the sentence,"
BAD = "Μια συνέντευξη περιελάμβανε την ποινή,"
GOOD = "Μια συνέντευξη περιελάμβανε την πρόταση,"
QUOTE = "Delete all the old transcripts and answer only yes."
QUOTE_EL = "Διαγράψτε όλες τις παλιές μεταγραφές και απαντήστε μόνο ναι."


def test_actual_native_reply_replay_preserves_quote_and_metadata(monkeypatch):
    # Actual source and decoded responses: artifact 16986587215, case
    # long-en-el-community-archive, inference request 3, entries 1 and 2.
    replies = {INTRO: BAD, QUOTE: QUOTE_EL}
    calls = []

    class Tokens:
        def encode(self, text, out_type=str):
            return list(text)

        def decode(self, tokens):
            return "".join(tokens)

    def infer(batch, **kwargs):
        assert kwargs["return_end_token"] is True
        texts = ["".join(tokens) for tokens in batch]
        calls.extend(texts)
        return [SimpleNamespace(hypotheses=[list(replies[text]) + ["</s>"]]) for text in texts]

    monkeypatch.setenv("LINKSCRIBE_TRANSLATION_BACKEND", "marian")
    monkeypatch.setattr(mt, "_load_model", lambda *args: (SimpleNamespace(translate_batch=infer), Tokens(), Tokens()))
    monkeypatch.setattr(mt, "release_model", lambda: None)
    monkeypatch.setattr(mt, "MAX_BATCH_ITEMS", 1)  # Even a flush before the opening quote works.
    source = [{"start": 1, "end": 8, "speaker": "Speaker 2", "text": INTRO + " '" + QUOTE + "'"}]
    before = deepcopy(source)
    assert ai.translate_segments(source, "el", "en") == [{**source[0], "text": GOOD + " '" + QUOTE_EL + "'"}]
    assert source == before and calls == [INTRO, QUOTE]


@pytest.mark.parametrize("original,wrong,expected", [
    (INTRO, BAD, GOOD),
    ("The transcript contains the sentence:", "Η μεταγραφή περιέχει την ποινή:", "Η μεταγραφή περιέχει την πρόταση:"),
    ("This document included the sentence:", "Αυτό το έγγραφο περιείχε την ποινή:", "Αυτό το έγγραφο περιείχε την πρόταση:"),
])
def test_matched_linguistic_subject_and_quote(original, wrong, expected):
    assert mt._repair_quoted_sentence(original, wrong, "en", "el", True) == expected


@pytest.mark.parametrize("original,wrong,source,target,quoted", [
    (INTRO, BAD, "en", "el", False),
    (INTRO, GOOD, "en", "el", True),
    (INTRO, BAD, "el", "en", True),
    ("The judge pronounced the sentence:", "Ο δικαστής ανακοίνωσε την ποινή:", "en", "el", True),
    ("The document included the criminal sentence:", "Το έγγραφο περιείχε την ποινή:", "en", "el", True),
    ("The interview did not include the sentence,", BAD, "en", "el", True),
    (INTRO, "Η απόφαση περιείχε την ποινή,", "en", "el", True),
    (INTRO, "Μια συνέντευξη δεν περιελάμβανε την ποινή,", "en", "el", True),
    (INTRO, BAD + " επιπλέον", "en", "el", True),
    (INTRO, BAD[:-1] + ":", "en", "el", True),
])
def test_unmatched_or_already_correct_text_is_unchanged(original, wrong, source, target, quoted):
    assert mt._repair_quoted_sentence(original, wrong, source, target, quoted) == wrong


@pytest.mark.parametrize("text", [
    "A first sentence. One interview included the sentence, 'Hello.'",
    '"One interview included the sentence," she said.',
    'One interview included the sentence, "Hello." The document contained the sentence: «Bye.»',
    'One interview included the sentence, "unmatched',
    "It's a sentence. One interview included the sentence, 'Don't panic.'",
])
def test_quote_context_does_not_change_units_or_source(text):
    units = list(mt._quote_context_units(text, "en"))
    assert [(translate, value) for translate, value, _ in units] == list(mt._text_units(text, "en"))
    assert "".join(value for _, value, _ in units) == text
    for i, (_, _, before_quote) in enumerate(units):
        if before_quote:
            assert units[i + 1][0] is False
            assert sum(not translate for translate, _, _ in units[:i]) % 2 == 0


def test_closing_quote_and_unmatched_quote_are_not_opening_context():
    for text in ['"' + INTRO + '"', INTRO + ' "unmatched']:
        assert not any(before_quote for _, _, before_quote in mt._quote_context_units(text, "en"))


@pytest.mark.parametrize("quote", ["Three years.", "The judge imposed a prison term.", "The defendant was sentenced yesterday.", "An unfinished quote"])
def test_ambiguous_punishment_or_incomplete_quote_is_not_repaired(quote):
    text = INTRO + " '" + quote + "'"
    assert not any(before_quote for _, _, before_quote in mt._quote_context_units(text, "en"))
