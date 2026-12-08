"""Keep malformed core metadata from hiding unrelated saved transcripts."""
import io
import json
import sqlite3

import pytest

import library
import library_backup

ID = "a" * 32
PEER = "b" * 32
SOURCE = [{"start": 0, "end": 1, "text": "Αθήνα"}]
PEER_SOURCE = [{"start": 0, "end": 1, "text": "Healthy peer"}]
ORIGINAL = {"source": "uploaded:α.wav", "title": "Ελληνικός τίτλος",
            "language": "el", "method": "asr"}


@pytest.mark.parametrize("encoding,invalid", [
    ("UTF-8", "FF"), ("UTF-16le", "00D8"), ("UTF-16be", "D800")
])
@pytest.mark.parametrize("field", ["source", "language", "method"])
@pytest.mark.parametrize("damage", ["none", "text", "blob", "valid_blob"])
def test_core_metadata_isolation(tmp_path, monkeypatch, encoding, invalid, field, damage):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    with sqlite3.connect(library.DB_FILE) as conn:
        conn.execute(f"PRAGMA encoding='{encoding}'")
        conn.execute("CREATE TABLE encoding_probe (value TEXT)")
    library.save(ID, ORIGINAL["source"], ORIGINAL["title"],
                 ORIGINAL["language"], ORIGINAL["method"], SOURCE)
    library.save(PEER, "uploaded:b.wav", "Healthy title", "en", "asr", PEER_SOURCE)
    with library._transaction() as conn:
        conn.execute("UPDATE transcripts SET created_at=1")
        if damage == "text":
            conn.execute(f"UPDATE transcripts SET {field}=CAST(X'{invalid}' AS TEXT) WHERE id=?", (ID,))
        elif damage == "blob":
            conn.execute(f"UPDATE transcripts SET {field}=X'FF' WHERE id=?", (ID,))
        elif damage == "valid_blob":
            conn.execute(f"UPDATE transcripts SET {field}=CAST({field} AS BLOB) WHERE id=?", (ID,))

    def snapshot():
        with library._transaction() as conn:
            return [tuple(row) for row in conn.execute(
                f"SELECT id,hex({field}),typeof({field}),hex(segments),hex(plain_text),updated_at "
                "FROM transcripts ORDER BY id")]

    before = snapshot()
    page = library.list_page(limit=1)
    cursor = page["next_cursor"]
    following = library.list_page(limit=1, before=(cursor["created_at"], cursor["id"]))
    rows = {r["id"]: r for r in page["items"] + following["items"]}
    assert set(rows) == {ID, PEER}
    assert rows[PEER]["title"] == "Healthy title"
    assert rows[ID]["preview"] == "Αθήνα"
    for key, value in ORIGINAL.items():
        expected = f"Saved {field} unreadable." if key == field and damage != "none" else value
        assert rows[ID][key] == expected
    json.dumps(rows, ensure_ascii=False).encode("utf-8")
    assert [r["id"] for r in library.list_items("healthy")] == [PEER]
    assert [r["id"] for r in library.list_items("ΑΘΉΝΑ")] == [ID]
    assert [r["id"] for r in library.list_items("τίτλος")] == [ID]
    assert not library.list_items(f"Saved {field} unreadable.")
    assert library.get(PEER)["segments"] == PEER_SOURCE
    if damage == "none":
        record = library.get(ID)
        assert all(record[key] == value for key, value in ORIGINAL.items())
        assert not any(key.startswith("_") for key in record)
        assert record["segments"] == SOURCE
        assert library_backup.write_backup(io.BytesIO()) == 2
    else:
        with pytest.raises(library.UnreadableTranscript, match=f"{field} could not be read"):
            library.get(ID)
        with pytest.raises(library_backup.BackupInconsistent):
            library_backup.write_backup(io.BytesIO())
    assert snapshot() == before
