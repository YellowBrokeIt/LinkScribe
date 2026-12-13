"""Bounded chapter navigation must cover the end of long transcripts."""
from copy import deepcopy
import io
import json
import zipfile

import pytest

import app
import enhancements
import library
import library_backup
import evaluate_summary_quality as evaluator


@pytest.mark.parametrize("count", [99, 100, 101, 125, 201])
def test_bounded_chapters_span_all_source_maps(monkeypatch, count):
    source = [{"start": i * 10, "end": i * 10 + 5,
               "text": f"Part {i}. " + "A separate spoken sentence. " * 80}
              for i in range(count)]
    before = deepcopy(source)
    chunks = enhancements._summary_source_chunks(source, source_language="en")
    starts = list(dict.fromkeys(group[0]["start"] for group in chunks))
    assert len(starts) == count
    calls = []

    def reply(payload):
        calls.append(payload)
        properties = payload["response_schema"]["properties"]
        if "chapter_title" in properties:
            return {"notes": "Fact.", "chapter_title": f"Part {len(calls)}"}
        assert "key_points" in properties
        return {"summary": "The recording covered multiple parts.",
                "key_points": ["Several parts were discussed."]}

    monkeypatch.setattr(enhancements, "_ollama", reply)
    result = enhancements.summarize_segments(source, "en")
    actual = [chapter["start"] for chapter in result["chapters"]]
    assert len(actual) == min(count, 100)
    assert actual[0] == starts[0] and actual[-1] == starts[-1]
    assert actual == sorted(set(actual))
    assert set(actual) <= set(starts)
    if count <= 100:
        assert actual == starts
    else:
        # Every gap is either of the two integer sizes needed to evenly
        # distribute 99 intervals across the complete source-map sequence.
        indices = [starts.index(start) for start in actual]
        gaps = [b - a for a, b in zip(indices, indices[1:])]
        assert max(gaps) - min(gaps) <= 1
    assert [chapter["title"] for chapter in result["chapters"]] == [
        f"Part {starts.index(start) + 1}" for start in actual]
    assert len(calls) == count + 1
    assert [call["messages"][1]["content"] for call in calls[:-1]] == [
        enhancements._summary_excerpt(group) for group in chunks]
    assert source == before
    assert evaluator.expected_chapter_starts(chunks) == actual


def test_capped_chapter_exports_and_backup_preserve_final_marker(tmp_path, monkeypatch):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "source.sqlite3")
    source = [{"start": i * 10, "end": i * 10 + 5, "text": f"Part {i}"}
              for i in range(125)]
    chapters = [{"start": item["start"], "title": item["text"]} for item in source]
    summary = {"summary": "A recording.", "key_points": ["Many parts."],
               "chapters": enhancements._bounded_summary_chapters(chapters)}
    record_id = "a" * 32
    library.save(record_id, "uploaded:voice.wav", "Long recording", "en", "local_audio_ai",
                 source, summary=summary)
    record = library.get(record_id)
    assert record["summary"] == summary
    exports = app._exports(record)
    assert json.loads(exports["summary.json"]) == summary
    assert b"00:20:40.000: Part 124" in exports["summary.md"]
    assert b"limited to 100 markers" in exports["summary.md"]
    with zipfile.ZipFile(io.BytesIO(exports["transcript.zip"])) as archive:
        assert archive.read("summary.md") == exports["summary.md"]
        assert archive.read("summary.json") == exports["summary.json"]
    backup, count = library_backup.make_backup()
    assert count == 1
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "restored.sqlite3")
    assert library_backup.restore_backup(backup)["imported"] == 1
    assert library.get(record_id) == record
