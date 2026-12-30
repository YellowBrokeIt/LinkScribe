"""Title edits remain non-destructive when optional metadata cannot be decoded."""
import json
import sqlite3

import pytest
import library

SEGMENTS = [{"start": 0, "end": 2, "text": "Αρχικό κείμενο."}]
CHANGED = [{**SEGMENTS[0], "text": "Νέο κείμενο."}]


def seed(tmp_path, monkeypatch, raw, encoding="UTF-8"):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    with sqlite3.connect(library.DB_FILE) as conn:
        conn.execute(f"PRAGMA encoding='{encoding}'")
        conn.execute("CREATE TABLE encoding_probe (value TEXT)")
    with library._transaction() as conn:
        conn.execute("CREATE TABLE batch_queue_items (job_id TEXT, library_id TEXT, title TEXT, updated_at REAL, status TEXT NOT NULL DEFAULT 'done', error TEXT NOT NULL DEFAULT '', source TEXT NOT NULL DEFAULT 'source')")
        conn.execute("INSERT INTO batch_queue_items (job_id,library_id,title,updated_at) VALUES ('a','a','Original',1)")
        conn.execute("""INSERT INTO transcripts
            (id,source,title,language,method,segments,plain_text,translations,summary,highlights,processing_metadata,created_at,updated_at)
            VALUES ('a','source','Original','el','local_audio_ai',?,?,'{"en":[]}','{"summary":"saved"}','{}',?,1,1)""",
            (json.dumps(SEGMENTS, ensure_ascii=False), SEGMENTS[0]["text"], raw))
        if raw == "INVALID TEXT":
            conn.execute("UPDATE transcripts SET processing_metadata=CAST(X'FF' AS TEXT)")


def snapshot():
    with library._transaction() as conn:
        row = tuple(conn.execute("SELECT title,updated_at,hex(segments),hex(plain_text),hex(translations),hex(summary),hex(highlights),hex(processing_metadata),typeof(processing_metadata) FROM transcripts").fetchone())
        journal = tuple(conn.execute("SELECT * FROM batch_queue_items").fetchone())
    return row, journal


@pytest.mark.parametrize("raw", ["INVALID TEXT", "{", "[]", '{"api_key":"fixture"}', '{"x":NaN}', "["*2000+"]"*2000])
def test_rename_keeps_raw_data_and_source_edit_conflicts(tmp_path, monkeypatch, raw):
    seed(tmp_path, monkeypatch, raw)
    before, journal = snapshot()
    revision = library.update_revision("a", "Μετονομασία", SEGMENTS, expected_updated_at=1)
    after, updated_journal = snapshot()
    assert after == ("Μετονομασία", revision, *before[2:])
    assert updated_journal == (*journal[:2], "Μετονομασία", revision, *journal[4:])
    with pytest.raises(library.EditConflict, match="metadata is damaged"):
        library.update_revision("a", "Do not save", CHANGED, expected_updated_at=revision)
    assert snapshot() == (after, updated_journal)
    with pytest.raises(library.EditConflict, match="Reload"):
        library.update_revision("a", "Stale", SEGMENTS, expected_updated_at=1)
    assert snapshot() == (after, updated_journal)


@pytest.mark.parametrize("encoding", ["UTF-8", "UTF-16le", "UTF-16be"])
def test_healthy_source_edit_still_invalidates_enhancements(tmp_path, monkeypatch, encoding):
    raw = json.dumps({"recognition": {"model": "tiny"}, "warnings": ["Ελληνικά"], "translation": {}, "summary": {}}, ensure_ascii=False)
    seed(tmp_path, monkeypatch, raw, encoding)
    revision = library.update_revision("a", "Edited", CHANGED, expected_updated_at=1)
    with library._transaction() as conn:
        row = conn.execute("SELECT * FROM transcripts").fetchone()
        assert json.loads(row["segments"]) == CHANGED
        assert row["translations"] == "{}" and row["summary"] is None and row["highlights"] is None
        assert json.loads(row["processing_metadata"]) == {"recognition": {"model": "tiny"}, "warnings": ["Ελληνικά"], "user_edited": True}
        assert row["updated_at"] == revision
        assert tuple(conn.execute("SELECT title,updated_at FROM batch_queue_items").fetchone()) == ("Edited", revision)
