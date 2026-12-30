"""Recheck mandatory core metadata inside source mutation transactions."""
import sqlite3

import pytest

import library
from source_highlights import select_highlights

ID = "a" * 32
PEER = "b" * 32
SOURCE = [{"start": 0, "end": 2, "text": "Αρχικό κείμενο."}]
CHANGED = [{**SOURCE[0], "text": "Νέο κείμενο."}]


@pytest.mark.parametrize("encoding,invalid", [
    ("UTF-8", "FF"), ("UTF-16le", "00D8"), ("UTF-16be", "D800")
])
@pytest.mark.parametrize("field", ["source", "title", "language", "method"])
@pytest.mark.parametrize("damage", ["none", "text", "blob", "valid_blob"])
@pytest.mark.parametrize("operation", ["rename", "edit", "highlights"])
def test_mutation_core_admission(tmp_path, monkeypatch, encoding, invalid, field, damage, operation):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    with sqlite3.connect(library.DB_FILE) as conn:
        conn.execute(f"PRAGMA encoding='{encoding}'")
        conn.execute("CREATE TABLE encoding_probe (value TEXT)")
    for identifier in (ID, PEER):
        library.save(identifier, "uploaded:a.wav", "Τίτλος", "el", "asr", SOURCE)
    revision = library.get(ID)["updated_at"]
    highlights = select_highlights(SOURCE, source_language="el")
    # Emulate damage after the caller's successful read without changing its
    # optimistic-lock token. Include the mirrored batch title in the snapshot.
    with library._transaction() as conn:
        conn.execute("CREATE TABLE batch_queue_items (title TEXT, updated_at REAL, library_id TEXT, job_id TEXT, status TEXT NOT NULL DEFAULT 'done', error TEXT NOT NULL DEFAULT '', source TEXT NOT NULL DEFAULT 'uploaded:a.wav')")
        for identifier in (ID, PEER):
            conn.execute("INSERT INTO batch_queue_items (title,updated_at,library_id,job_id) VALUES (?,?,?,?)",
                         ("Τίτλος", revision, identifier, identifier))
        if damage == "text":
            conn.execute(f"UPDATE transcripts SET {field}=CAST(X'{invalid}' AS TEXT) WHERE id=?", (ID,))
        elif damage == "blob":
            conn.execute(f"UPDATE transcripts SET {field}=X'FF' WHERE id=?", (ID,))
        elif damage == "valid_blob":
            conn.execute(f"UPDATE transcripts SET {field}=CAST({field} AS BLOB) WHERE id=?", (ID,))

    def snapshot():
        with library._transaction() as conn:
            columns = ",".join(f"hex({name}),typeof({name})" for name in (
                "source", "title", "language", "method", "segments", "plain_text",
                "translations", "summary", "highlights", "processing_metadata"))
            return (
                [tuple(row) for row in conn.execute(
                    f"SELECT id,{columns},updated_at FROM transcripts ORDER BY id")],
                [tuple(row) for row in conn.execute(
                    "SELECT * FROM batch_queue_items ORDER BY library_id")],
            )

    def mutate():
        if operation == "highlights":
            return library.set_highlights(ID, highlights)
        return library.update_revision(ID, "New title",
                                       SOURCE if operation == "rename" else CHANGED,
                                       expected_updated_at=revision)

    before = snapshot()
    if damage != "none":
        with pytest.raises(library.UnreadableTranscript, match=f"{field} could not be read"):
            mutate()
        assert snapshot() == before
    else:
        assert mutate()
        after = snapshot()
        assert after != before
        assert after[0][1] == before[0][1] and after[1][1] == before[1][1]
        record = library.get(ID)
        assert record["segments"] == (CHANGED if operation == "edit" else SOURCE)
        assert record["title"] == ("Τίτλος" if operation == "highlights" else "New title")
        assert record["highlights"] == (highlights if operation == "highlights" else None)
        assert record["updated_at"] > revision
    assert library.get(PEER)["segments"] == SOURCE
