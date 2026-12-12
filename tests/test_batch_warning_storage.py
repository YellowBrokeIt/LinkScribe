"""Empty stored provenance is damaged, not an ordinary warning-free batch item."""
import json
import sqlite3

import pytest
import library

NOTICE = "Saved processing warnings could not be fully read; the library record was not changed."
HEALTHY = "Αρχική προειδοποίηση"


@pytest.mark.parametrize("encoding", ["UTF-8", "UTF-16le", "UTF-16be"])
@pytest.mark.parametrize("storage", ["empty-text", "empty-blob", "valid-text", "valid-blob", "invalid-json", "valid-empty-object", "zero", "duplicate-key"])
def test_warning_storage(tmp_path, monkeypatch, encoding, storage):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    with sqlite3.connect(library.DB_FILE) as conn:
        conn.execute(f"PRAGMA encoding='{encoding}'")
        conn.execute("CREATE TABLE encoding_probe(value TEXT)")
    healthy = json.dumps({"warnings": [HEALTHY]}, ensure_ascii=False)
    values = {"empty-text": "", "empty-blob": b"", "valid-text": healthy,
              "valid-blob": healthy.encode("utf-16"), "invalid-json": "{",
              "valid-empty-object": "{}", "zero": 0,
              "duplicate-key": '{"warnings":["one"],"warnings":["two"]}'}
    with library._transaction() as conn:
        for identifier, metadata in [("a", values[storage]), ("b", healthy)]:
            conn.execute("""INSERT INTO transcripts
                (id,source,title,language,method,segments,plain_text,processing_metadata,created_at,updated_at)
                VALUES (?, 'source', 'title', 'el', 'local_audio_ai', '[]', '', ?, 1, 1)""", (identifier, metadata))

    def snapshot():
        with library._transaction() as conn:
            return [tuple(row) for row in conn.execute("SELECT id,typeof(processing_metadata),hex(processing_metadata),updated_at FROM transcripts ORDER BY id")]

    before = snapshot()
    expected = [HEALTHY] if storage in {"valid-text", "valid-blob"} else [] if storage == "valid-empty-object" else [NOTICE]
    assert library.get_processing_warnings(["a", "b", "missing", "a"]) == {"a": expected, "b": [HEALTHY]}
    assert snapshot() == before
