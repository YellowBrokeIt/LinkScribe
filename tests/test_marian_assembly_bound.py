"""Bound the native translation accumulator before another model batch."""
import copy
from types import SimpleNamespace

import pytest
import marian_translation as mt


class Tokenizer:
    def encode(self, text, out_type=str):
        return list(text)

    def decode(self, tokens):
        return "".join(tokens)


def install(monkeypatch, replies, batch_items=2):
    calls = []
    iterator = iter(replies)

    def infer(tokens, **options):
        calls.append(["".join(item) for item in tokens])
        assert options["return_end_token"] is True
        results = []
        for _ in tokens:
            reply = next(iterator)
            pieces = [reply[i:i + 8] for i in range(0, len(reply), 8)]
            results.append(SimpleNamespace(hypotheses=[pieces + ["</s>"]]))
        return results

    engine = SimpleNamespace(translate_batch=infer)
    tokenizer = Tokenizer()
    monkeypatch.setattr(mt, "_load_model", lambda *args: (engine, tokenizer, tokenizer))
    if batch_items is not None:
        monkeypatch.setattr(mt, "MAX_BATCH_ITEMS", batch_items)
    return calls


@pytest.mark.parametrize("letter", ["a", "α", "😀"])
def test_native_oversized_assembly_stops_next_batch(monkeypatch, letter):
    # Each returned fragment remains within the native 16 KiB reply limit.
    source = [{"start": 1, "end": 2, "text": " ".join(f"Sentence {i}." for i in range(10)),
               "speaker": "A"}]
    before = copy.deepcopy(source)
    calls = install(monkeypatch, [letter * 4000] * 10)
    with pytest.raises(mt.TranslationError, match="saved transcript segment limit"):
        mt.translate_segments(source, "en", "el")
    assert len(calls) == 4  # Seven replies exceed the cap, in the fourth batch.
    assert calls[-1] == ["Sentence 6.", "Sentence 7."]
    assert source == before


@pytest.mark.parametrize("extra", [0, 1])
def test_exact_boundary_includes_quotes_and_whitespace(monkeypatch, extra):
    replies = ["α" * 6000] * 3 + ["α" * (6994 + extra)]
    source = [{"text": "« first. second. third. fourth»", "start": 0, "end": 1, "speaker": "B"}]
    calls = install(monkeypatch, replies)
    if extra:
        with pytest.raises(mt.TranslationError, match="saved transcript segment limit"):
            mt.translate_segments(source, "en", "el")
    else:
        result = mt.translate_segments(source, "en", "el")
        assert len(result[0]["text"]) == 25000
        assert result[0]["text"] == "« " + " ".join(replies) + "»"
        assert result[0]["speaker"] == "B"
    assert calls == [["first.", "second."], ["third.", "fourth"]]


def test_each_segment_has_independent_budget(monkeypatch):
    source = [{"text": "One. Two. Three. Four.", "start": 0, "end": 1},
              {"text": "Five. Six. Seven. Eight.", "start": 1, "end": 2}]
    calls = install(monkeypatch, ["α" * 6000] * 8)
    result = mt.translate_segments(source, "en", "el")
    assert [len(row["text"]) for row in result] == [24003, 24003]
    assert len(calls) == 4


def test_production_batch_size_does_not_run_remaining_sentences(monkeypatch):
    source = [{"text": " ".join(f"Sentence {i}." for i in range(40))}]
    calls = install(monkeypatch, ["α" * 4000] * 40, batch_items=None)
    with pytest.raises(mt.TranslationError, match="saved transcript segment limit"):
        mt.translate_segments(source, "en", "el")
    assert len(calls) == 1
    assert len(calls[0]) == mt.MAX_BATCH_ITEMS == 8
