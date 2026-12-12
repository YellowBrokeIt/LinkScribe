"""Batch export reads must share optional-highlight recovery without losing their WAL snapshot."""
import json
import sqlite3

import pytest

import batch_store
import library
from source_highlights import NOTICE, _excerpt, _source_details

SEGMENTS = [{"start": 0, "end": 2, "text": "Απόφαση: περιμένουμε.", "speaker": "Speaker 1"}]
WARN = "Αρχική προειδοποίηση"
RECOVERY = "Saved source highlights were damaged or no longer matched the transcript. Create them again; the original transcript is retained."


def valid_highlights():
    return {"kind": "source_highlights", "version": 1,
            "method": "deterministic_source_selection",
            "source_sha256": _source_details(SEGMENTS)[0], "source_segment_count": 1,
            "selected_segment_count": 1, "excerpts": [_excerpt(SEGMENTS, 0, 0)],
            "warnings": [NOTICE]}


def seed(tmp_path, monkeypatch, encoding="UTF-8"):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    with sqlite3.connect(library.DB_FILE) as conn:
        conn.execute(f"PRAGMA encoding='{encoding}'")
        conn.execute("CREATE TABLE encoding_probe (value TEXT)")
    with batch_store._db() as conn:
        conn.execute("INSERT INTO batch_queue VALUES ('batch','{}','done',1,1)")
        for position, identifier in enumerate(("a", "b")):
            conn.execute("""INSERT INTO transcripts
                (id,source,title,language,method,segments,plain_text,translations,summary,
                 highlights,processing_metadata,created_at,updated_at)
                VALUES (?, 'source', 'τίτλος', 'el', 'local_audio_ai',?,?,?,?,?,?,1,1)""",
                (identifier, json.dumps(SEGMENTS, ensure_ascii=False), SEGMENTS[0]["text"],
                 json.dumps({"en": [{**SEGMENTS[0], "text": "Decision: we will wait."}]}), json.dumps({"summary": "saved", "key_points": [], "chapters": []}), json.dumps(valid_highlights(), ensure_ascii=False),
                 json.dumps({"warnings": [WARN]}, ensure_ascii=False)))
            conn.execute("INSERT INTO batch_queue_items VALUES ('batch',?,?,'source','τίτλος','done','',?,1)",
                         (position, identifier, identifier))


def raw_snapshot():
    with batch_store._db() as conn:
        records = [tuple(row) for row in conn.execute(
            "SELECT id,hex(highlights),typeof(highlights),hex(segments),hex(translations),"
            "hex(summary),hex(processing_metadata),updated_at FROM transcripts ORDER BY id")]
        journal = [tuple(row) for row in conn.execute("SELECT * FROM batch_queue_items ORDER BY position")]
    return records, journal


@pytest.mark.parametrize("storage", ["invalid-text", "invalid-blob", "deep-json", "stale", "absent",
                                     "valid-text", "utf16-blob", "utf16le-database", "utf16be-database"])
def test_batch_snapshot_matches_individual_read(tmp_path, monkeypatch, storage):
    encoding = {"utf16le-database": "UTF-16le", "utf16be-database": "UTF-16be"}.get(storage, "UTF-8")
    seed(tmp_path, monkeypatch, encoding)
    with library._transaction() as conn:
        if storage == "invalid-text":
            conn.execute("UPDATE transcripts SET highlights=CAST(X'FF' AS TEXT) WHERE id='a'")
        elif storage == "invalid-blob":
            conn.execute("UPDATE transcripts SET highlights=X'FF' WHERE id='a'")
        elif storage in {"deep-json", "stale", "absent", "utf16-blob"}:
            raw = {"deep-json": "[" * 10000 + "]" * 10000, "stale": json.dumps({**valid_highlights(), "source_sha256": "wrong"}),
                   "absent": None, "utf16-blob": sqlite3.Binary(json.dumps(valid_highlights(), ensure_ascii=False).encode("utf-16"))}[storage]
            conn.execute("UPDATE transcripts SET highlights=? WHERE id='a'", (raw,))
    before = raw_snapshot()
    expected = library.get("a")
    with batch_store.archive_snapshot("batch") as (stored, read):
        assert [item["id"] for item in stored["jobs"]] == ["a", "b"]
        record = read("a")
        assert record == expected
        assert record["segments"] == SEGMENTS
        assert record["translations"] == {"en": [{**SEGMENTS[0], "text": "Decision: we will wait."}]} and record["summary"] == {"summary": "saved", "key_points": [], "chapters": []}
        damaged = storage in {"invalid-text", "invalid-blob", "deep-json", "stale"}
        assert record["processing_metadata"]["warnings"] == ([WARN, RECOVERY] if damaged else [WARN])
        assert record["highlights"] == (None if damaged or storage == "absent" else valid_highlights())
        assert read("b")["highlights"] == valid_highlights()
        assert read("missing") is None
        json.dumps(record, ensure_ascii=False).encode("utf-8")
    assert raw_snapshot() == before


def test_shared_reader_does_not_open_new_snapshot(tmp_path, monkeypatch):
    seed(tmp_path, monkeypatch)
    with batch_store.archive_snapshot("batch") as (stored, read):
        original = read("b")
        with library._transaction() as conn:
            conn.execute("UPDATE transcripts SET highlights=CAST(X'FF' AS TEXT),title='new' WHERE id='b'")
        assert read("b") == original
        assert library.get("b")["title"] == "new"
        assert library.get("b")["processing_metadata"]["warnings"] == [WARN, RECOVERY]
    with batch_store.archive_snapshot("batch") as (_, read):
        assert read("b") == library.get("b")


def test_mandatory_damage_still_propagates(tmp_path, monkeypatch):
    seed(tmp_path, monkeypatch)
    with library._transaction() as conn:
        conn.execute("UPDATE transcripts SET segments='{' WHERE id='a'")
    before = raw_snapshot()
    with batch_store.archive_snapshot("batch") as (_, read):
        with pytest.raises(library.UnreadableTranscript) as exc:
            read("a")
        assert isinstance(exc.value.__cause__, json.JSONDecodeError)
        assert read("b")["segments"] == SEGMENTS
    assert raw_snapshot() == before


def test_actual_zip_keeps_all_healthy_exports_and_reports_optional_damage(tmp_path, monkeypatch):
    import io
    import zipfile
    import app

    seed(tmp_path, monkeypatch)
    translation = [{**SEGMENTS[0], "text": "Decision: we will wait."}]
    summary = {"summary": "Decision to wait.", "key_points": ["Wait."],
               "chapters": [{"start": 0, "title": "Decision"}]}
    with library._transaction() as conn:
        conn.execute("UPDATE transcripts SET translations=?,summary=?",
                     (json.dumps({"en": translation}), json.dumps(summary)))
        conn.execute("UPDATE transcripts SET highlights=CAST(X'FF' AS TEXT) WHERE id='a'")
    before = raw_snapshot()
    with zipfile.ZipFile(io.BytesIO(app._batch_archive("batch"))) as archive:
        assert archive.testzip() is None
        report = json.loads(archive.read("batch-report.json"))
        assert report["completed"] == 2 and report["failed"] == 0
        assert report["items"][0]["warnings"] == [WARN, RECOVERY]
        assert report["items"][1]["warnings"] == [WARN]
        for prefix in ("01_a/", "02_b/"):
            assert {prefix + name for name in ("transcript.txt", "transcript.srt", "transcript.vtt",
                    "transcript.json", "translation_en.txt", "translation_en.json", "translation_en.srt",
                    "translation_en.vtt", "summary.json", "summary.md")} <= set(archive.namelist())
            assert SEGMENTS[0]["text"] in archive.read(prefix + "transcript.txt").decode("utf-8")
            assert json.loads(archive.read(prefix + "translation_en.json"))["segments"] == translation
            assert json.loads(archive.read(prefix + "summary.json")) == summary
        assert "01_a/highlights.json" not in archive.namelist()
        assert "01_a/highlights.md" not in archive.namelist()
        assert json.loads(archive.read("02_b/highlights.json")) == valid_highlights()
        assert "02_b/highlights.md" in archive.namelist()
    assert raw_snapshot() == before
