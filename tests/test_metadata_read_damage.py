"""Optional provenance damage must not hide an otherwise readable transcript."""
import json
import sqlite3

import pytest

import batch_store
import library

NOTICE = "Saved processing metadata could not be fully read; the library record was not changed."
HIGHLIGHT_NOTICE = "Saved source highlights were damaged or no longer matched the transcript. Create them again; the original transcript is retained."
WARN = "Αρχική προειδοποίηση"
SEGMENTS = [{"start": 0, "end": 2, "text": "Απόφαση: περιμένουμε.", "speaker": "Speaker 1"}]
HEALTHY = {"recognition": {"model": "tiny"}, "warnings": [WARN], "user_edited": True}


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
                 processing_metadata,created_at,updated_at)
                VALUES (?, 'source', 'τίτλος', 'el', 'local_audio_ai',?,?,?,?,?,1,1)""",
                (identifier, json.dumps(SEGMENTS, ensure_ascii=False), SEGMENTS[0]["text"],
                 json.dumps({"en": [{**SEGMENTS[0], "text": "Decision: we will wait."}]}), json.dumps({"summary": "saved", "key_points": [], "chapters": []}), json.dumps(HEALTHY, ensure_ascii=False)))
            conn.execute("INSERT INTO batch_queue_items VALUES ('batch',?,?,'source','τίτλος','done','',?,1)",
                         (position, identifier, identifier))


def raw_snapshot():
    with batch_store._db() as conn:
        records = [tuple(row) for row in conn.execute(
            "SELECT id,hex(processing_metadata),typeof(processing_metadata),hex(highlights),"
            "hex(segments),hex(translations),hex(summary),updated_at FROM transcripts ORDER BY id")]
        journal = [tuple(row) for row in conn.execute("SELECT * FROM batch_queue_items ORDER BY position")]
    return records, journal


@pytest.mark.parametrize("bad,expected", [
    ("{", {"warnings": [NOTICE]}),
    ("[" * 2000 + "]" * 2000, {"warnings": [NOTICE]}),
    (sqlite3.Binary(b"\xff"), {"warnings": [NOTICE]}),
    ("[]", {"warnings": [NOTICE]}),
    ("", {"warnings": [NOTICE]}),
    ('{"warnings":1,"recognition":{"model":"tiny"}}',
     {"recognition": {"model": "tiny"}, "warnings": [NOTICE]}),
    ('{"warnings":["keep","\\ud800",1],"recognition":{"model":"tiny"}}',
     {"recognition": {"model": "tiny"}, "warnings": ["keep", NOTICE]}),
    ('{"warnings":["keep"],"recognition":{"model":"\\ud800"}}', {"warnings": ["keep", NOTICE]}),
    ('{"warnings":["keep"],"value":NaN}', {"warnings": ["keep", NOTICE]}),
    ('{"warnings":["keep"],"api_key":"not-a-real-secret"}', {"warnings": ["keep", NOTICE]}),
])
def test_damaged_metadata_read_parity(tmp_path, monkeypatch, bad, expected):
    seed(tmp_path, monkeypatch)
    with library._transaction() as conn:
        conn.execute("UPDATE transcripts SET processing_metadata=? WHERE id='a'", (bad,))
    before = raw_snapshot()
    record = library.get("a")
    assert record["processing_metadata"] == expected
    assert record["segments"] == SEGMENTS
    assert record["translations"] == {"en": [{**SEGMENTS[0], "text": "Decision: we will wait."}]} and record["summary"] == {"summary": "saved", "key_points": [], "chapters": []}
    json.dumps(record, ensure_ascii=False, allow_nan=False).encode("utf-8")
    with batch_store.archive_snapshot("batch") as (stored, read):
        assert [item["id"] for item in stored["jobs"]] == ["a", "b"]
        assert read("a") == record
        assert read("b")["processing_metadata"] == HEALTHY
    assert raw_snapshot() == before


def test_invalid_text_and_highlights_report_both_problems(tmp_path, monkeypatch):
    seed(tmp_path, monkeypatch)
    with library._transaction() as conn:
        conn.execute("UPDATE transcripts SET processing_metadata=CAST(X'FF' AS TEXT),highlights='{' WHERE id='a'")
    before = raw_snapshot()
    record = library.get("a")
    assert record["processing_metadata"] == {"warnings": [NOTICE, HIGHLIGHT_NOTICE]}
    assert record["highlights"] is None and record["segments"] == SEGMENTS
    with batch_store.archive_snapshot("batch") as (_, read):
        assert read("a") == record
        assert read("b")["processing_metadata"] == HEALTHY
    assert raw_snapshot() == before


@pytest.mark.parametrize("storage", ["utf8-text", "utf16-blob", "utf16le-database", "utf16be-database"])
def test_healthy_metadata_exactly_preserved(tmp_path, monkeypatch, storage):
    encoding = {"utf16le-database": "UTF-16le", "utf16be-database": "UTF-16be"}.get(storage, "UTF-8")
    seed(tmp_path, monkeypatch, encoding)
    if storage == "utf16-blob":
        with library._transaction() as conn:
            conn.execute("UPDATE transcripts SET processing_metadata=? WHERE id='a'",
                         (sqlite3.Binary(json.dumps(HEALTHY, ensure_ascii=False).encode("utf-16")),))
    before = raw_snapshot()
    assert library.get("a")["processing_metadata"] == HEALTHY
    with batch_store.archive_snapshot("batch") as (_, read):
        assert read("a")["processing_metadata"] == HEALTHY
    assert raw_snapshot() == before


def test_mandatory_damage_still_propagates(tmp_path, monkeypatch):
    seed(tmp_path, monkeypatch)
    with library._transaction() as conn:
        conn.execute("UPDATE transcripts SET segments='{' WHERE id='a'")
    before = raw_snapshot()
    with pytest.raises(library.UnreadableTranscript) as exc:
        library.get("a")
    assert isinstance(exc.value.__cause__, json.JSONDecodeError)
    with batch_store.archive_snapshot("batch") as (_, read):
        with pytest.raises(library.UnreadableTranscript) as exc:
            read("a")
        assert isinstance(exc.value.__cause__, json.JSONDecodeError)
        assert read("b")["processing_metadata"] == HEALTHY
    assert raw_snapshot() == before
