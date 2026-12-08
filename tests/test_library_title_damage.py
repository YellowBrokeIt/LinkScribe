"""Isolate damaged mandatory titles without hiding healthy library records."""
import io
import sqlite3

import pytest

import library
import library_backup

ID = "a" * 32
PEER = "b" * 32
SOURCE = [{"start": 0, "end": 1, "text": "Αθήνα"}]
PEER_SOURCE = [{"start": 0, "end": 1, "text": "Healthy peer"}]


def snapshot():
    with library._transaction() as conn:
        return [tuple(row) for row in conn.execute(
            "SELECT id,hex(title),typeof(title),hex(segments),hex(plain_text),updated_at "
            "FROM transcripts ORDER BY id")]


@pytest.mark.parametrize("encoding,invalid", [
    ("UTF-8", "FF"), ("UTF-16le", "00D8"), ("UTF-16be", "D800")
])
@pytest.mark.parametrize("damage", ["none", "text", "blob"])
def test_title_isolation(tmp_path, monkeypatch, encoding, invalid, damage):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    with sqlite3.connect(library.DB_FILE) as conn:
        conn.execute(f"PRAGMA encoding='{encoding}'")
        conn.execute("CREATE TABLE encoding_probe (value TEXT)")
    library.save(ID, "uploaded:a.wav", "Ελληνικός τίτλος", "el", "asr", SOURCE)
    library.save(PEER, "uploaded:b.wav", "Healthy title", "en", "asr", PEER_SOURCE)
    with library._transaction() as conn:
        if damage == "text":
            conn.execute(f"UPDATE transcripts SET title=CAST(X'{invalid}' AS TEXT) WHERE id=?", (ID,))
        elif damage == "blob":
            conn.execute("UPDATE transcripts SET title=X'FF' WHERE id=?", (ID,))
    before = snapshot()

    page = library.list_page(limit=1)
    cursor = page["next_cursor"]
    following = library.list_page(limit=1, before=(cursor["created_at"], cursor["id"]))
    rows = {r["id"]: r for r in page["items"] + following["items"]}
    assert set(rows) == {ID, PEER}
    assert rows[PEER]["title"] == "Healthy title"
    assert rows[ID]["title"] == ("Ελληνικός τίτλος" if damage == "none" else "Saved title unreadable.")
    assert rows[ID]["preview"] == "Αθήνα"
    assert [r["id"] for r in library.list_items("healthy")] == [PEER]
    assert [r["id"] for r in library.list_items("ΑΘΉΝΑ")] == [ID]
    assert [r["id"] for r in library.list_items("τίτλος")] == ([ID] if damage == "none" else [])
    assert not library.list_items("Saved title unreadable.")
    assert library.get(PEER)["segments"] == PEER_SOURCE
    if damage == "none":
        assert library.get(ID)["title"] == "Ελληνικός τίτλος"
        assert library.get(ID)["segments"] == SOURCE
        assert library_backup.write_backup(io.BytesIO()) == 2
    else:
        with pytest.raises(library.UnreadableTranscript, match="title could not be read"):
            library.get(ID)
        with pytest.raises(library_backup.BackupInconsistent):
            library_backup.write_backup(io.BytesIO())
    assert snapshot() == before
