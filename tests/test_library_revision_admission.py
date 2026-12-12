"""Reject damaged revision tokens rather than silently rewriting library data."""
import math
import sqlite3

import pytest

import library
from source_highlights import select_highlights


ID = "a" * 32
SOURCE = [{"start": 0, "end": 2, "text": "Αρχικό κείμενο."}]
CHANGED = [{**SOURCE[0], "text": "Νέο κείμενο."}]


@pytest.mark.parametrize("value", [
    float("-inf"), float("inf"), -1.0, "broken", b"123", b"\xff", 0., 1., 123.5, 1e100
])
@pytest.mark.parametrize("clock", [50., 0., float("nan"), float("inf"), -1.])
def test_revision_native_sqlite_affinity(value, clock, monkeypatch):
    with sqlite3.connect(":memory:") as conn:
        conn.execute("CREATE TABLE transcripts (updated_at REAL NOT NULL, title TEXT NOT NULL)")
        conn.execute("INSERT INTO transcripts VALUES (?,?)", (value, "original"))
        conn.commit()
        before = conn.execute("SELECT typeof(updated_at),updated_at,title FROM transcripts").fetchone()
        prev = before[1]
        valid = (type(prev) in (float, int) and math.isfinite(prev) and prev >= 0
                 and math.isfinite(clock) and clock >= 0)
        monkeypatch.setattr(library.time, "time", lambda: clock)
        if valid:
            result = library._next_revision(prev)
            assert math.isfinite(result) and result > prev
        else:
            with pytest.raises(library.EditConflict):
                library._next_revision(prev)
            assert conn.execute("SELECT typeof(updated_at),updated_at,title FROM transcripts").fetchone() == before


def test_revision_largest_finite_value(monkeypatch):
    monkeypatch.setattr(library.time, "time", lambda: 50.)
    with pytest.raises(library.EditConflict):
        library._next_revision(float.fromhex("0x1.fffffffffffffp1023"))


@pytest.mark.parametrize("operation", ["rename", "edit", "highlights", "warning"])
@pytest.mark.parametrize("bad_revision", [float("-inf"), float("inf"), -1., "broken", b"123"])
def test_revision_refuses_real_library_mutations(tmp_path, monkeypatch, operation, bad_revision):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    library.save(ID, "uploaded:a.wav", "Title", "el", "asr", SOURCE)
    highlights = select_highlights(SOURCE, source_language="el")
    with library._transaction() as conn:
        conn.execute("CREATE TABLE batch_queue_items (title TEXT, updated_at REAL, library_id TEXT, job_id TEXT)")
        conn.execute("INSERT INTO batch_queue_items VALUES (?,?,?,?)", ("Title", 1., ID, ID))
        conn.execute("UPDATE transcripts SET updated_at=? WHERE id=?", (bad_revision, ID))

    def snapshot():
        with library._transaction() as conn:
            return (tuple(conn.execute("SELECT *,typeof(updated_at) FROM transcripts").fetchone()),
                    tuple(conn.execute("SELECT * FROM batch_queue_items").fetchone()))

    before = snapshot()
    with pytest.raises(library.EditConflict, match="revision is damaged"):
        if operation == "rename":
            library.update_revision(ID, "Changed", SOURCE)
        elif operation == "edit":
            library.update_revision(ID, "Changed", CHANGED)
        elif operation == "highlights":
            library.set_highlights(ID, highlights)
        else:
            library.append_processing_warning(ID, "New warning")
    assert snapshot() == before
