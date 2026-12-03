"""A bounded closing map has its own note budget; not a semantic-model pass."""
from copy import deepcopy

import pytest
import enhancements


def _source(count, text):
    return [{"start": index * 10, "speaker": f"Speaker {index % 2 + 1}",
             "text": f"Segment {index}. {text}"} for index in range(count)]


def test_dense_closing_excerpt_gets_independent_map_with_exact_source_coverage(monkeypatch):
    source = _source(12, "x" * 410)
    original = deepcopy(source)
    chunks = enhancements._summary_source_chunks(source)
    assert len(chunks) == 3
    assert [part["source_index"] for group in chunks for part in group] == list(range(12))
    assert chunks[-1][0]["source_index"] > chunks[-2][0]["source_index"]
    assert [part["text"] for group in chunks for part in group] == [part["text"] for part in source]
    assert all(len(enhancements._summary_excerpt(group).encode("utf-8")) <= 3200 for group in chunks)
    # English dense maps may be split further; the original closing group
    # still has its own request and the entire source stays in order.
    english_chunks = enhancements._summary_source_chunks(source, source_language="en")
    assert english_chunks[-1] == chunks[-1]
    assert [part for group in english_chunks for part in group] == [part for group in chunks for part in group]
    calls = []

    def reply(payload):
        calls.append(payload)
        if "notes" in payload["response_schema"]["properties"]:
            return {"notes": f"Source group {len(calls)}.", "chapter_title": "Section"}
        return {"summary": "The source was reviewed.", "key_points": ["A review occurred."]}

    monkeypatch.setattr(enhancements, "_ollama", reply)
    result = enhancements.summarize_segments(source, "en")
    assert [call["messages"][1]["content"] for call in calls[:-1]] == [
        enhancements._summary_excerpt(group) for group in english_chunks]
    assert [chapter["start"] for chapter in result["chapters"]] == [group[0]["start"] for group in english_chunks]
    assert source == original


def test_short_or_already_isolated_ending_does_not_add_map():
    assert len(enhancements._summary_source_chunks(_source(5, "x" * 410))) == 1
    assert len(enhancements._summary_source_chunks(_source(4, "x" * 2100))) == 4
    assert len(enhancements._summary_source_chunks(_source(8, "x" * 410))) == 2


@pytest.mark.parametrize("language,target", [("el-GR", 150), ("en", 300)])
def test_compact_intermediate_prompt_keeps_hard_contract(monkeypatch, language, target):
    calls = []

    def reply(payload):
        calls.append(payload)
        if "notes" in payload["response_schema"]["properties"]:
            return {"notes": "Fact.", "chapter_title": "Section"}
        return {"summary": "A fact.", "key_points": ["One fact."]}

    monkeypatch.setattr(enhancements, "_ollama", reply)
    enhancements.summarize_segments(_source(4, "x" * 2100), language)
    for payload in calls[:-1]:
        prompt = payload["messages"][0]["content"]
        if language.startswith("el"):
            assert f"{target} χαρακτήρες" in prompt
            assert "Διάβασε πρώτα όλο το κείμενο" in prompt
            assert "νεότερες επιβεβαιωμένες αποφάσεις" in prompt
        else:
            assert f"Aim for {target} characters" in prompt
            assert "Read the whole input before writing" in prompt
            assert "later confirmed decisions" in prompt
        assert payload["response_schema"]["properties"]["notes"]["maxLength"] == 420
        assert payload["num_predict"] == 384
    assert "Aim for" not in calls[-1]["messages"][0]["content"]
