"""A damaged derived search cache must not hide intact source or healthy peers."""
import pytest

import library
import library_backup

ID = "a" * 32
OTHER = "b" * 32
SOURCE = [{"start": 0, "end": 2, "text": "Αρχικό κείμενο στην Αθήνα."}]


@pytest.fixture
def records(tmp_path, monkeypatch):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    library.save(ID, "uploaded:clip.wav", "Damaged cache", "el", "asr", SOURCE)
    library.save(OTHER, "uploaded:other.wav", "Healthy", "en", "asr",
                 [{"start": 0, "end": 2, "text": "Healthy transcript."}])
    with library._transaction() as conn:
        conn.execute("UPDATE transcripts SET plain_text=CAST(X'FF' AS TEXT) WHERE id=?", (ID,))


def snapshot():
    with library._transaction() as conn:
        return [tuple(row) for row in conn.execute(
            "SELECT id,hex(segments),hex(plain_text),hex(processing_metadata),updated_at "
            "FROM transcripts ORDER BY id")]


def test_read_recovers_derived_cache_without_rewriting(records):
    before = snapshot()
    record = library.get(ID)
    assert record["segments"] == SOURCE
    assert record["plain_text"] == SOURCE[0]["text"]
    assert any("search" in w.lower() and "not changed" in w
               for w in record["processing_metadata"]["warnings"])
    assert snapshot() == before


def test_listing_search_and_paging_recover_cache(records):
    before = snapshot()
    page = library.list_page(limit=1)
    cursor = page["next_cursor"]
    second = library.list_page(limit=1, before=(cursor["created_at"], cursor["id"]))
    rows = {r["id"]: r for r in page["items"] + second["items"]}
    assert set(rows) == {ID, OTHER}
    assert rows[ID]["preview"] == SOURCE[0]["text"]
    for query, expected in (("ΑΘΉΝΑ", ID), ("damaged cache", ID), ("healthy", OTHER)):
        assert [r["id"] for r in library.list_items(query)] == [expected]
    assert snapshot() == before


def test_damaged_source_and_cache_do_not_block_peers(records):
    with library._transaction() as conn:
        conn.execute("UPDATE transcripts SET segments=CAST(X'FF' AS TEXT) WHERE id=?", (ID,))
    before = snapshot()
    rows = {r["id"]: r for r in library.list_items()}
    assert set(rows) == {ID, OTHER}
    assert "unreadable" in rows[ID]["preview"].lower()
    assert [r["id"] for r in library.list_items("healthy")] == [OTHER]
    assert [r["id"] for r in library.list_items("damaged cache")] == [ID]
    with pytest.raises(library.UnreadableTranscript):
        library.get(ID)
    assert snapshot() == before


def test_backup_still_rejects_raw_damage(records):
    import io
    before = snapshot()
    with pytest.raises(library_backup.BackupInconsistent):
        library_backup.write_backup(io.BytesIO())
    assert snapshot() == before


@pytest.mark.parametrize("encoding", ["UTF-8", "UTF-16le", "UTF-16be"])
@pytest.mark.parametrize("damage", [None, "text", "blob"])
def test_cache_respects_database_encoding(tmp_path, monkeypatch, encoding, damage):
    import sqlite3

    monkeypatch.setattr(library, "DB_FILE", tmp_path / "encoded.sqlite3")
    with sqlite3.connect(library.DB_FILE) as conn:
        conn.execute(f"PRAGMA encoding='{encoding}'")
        conn.execute("CREATE TABLE encoding_probe (value TEXT)")
    # ASCII-only UTF-16 bytes can decode as UTF-8 without an exception,
    # introducing NULs; Greek bytes may instead trigger a false warning.
    source = [{"start": 0, "end": 1, "text": "ASCII text"}, *SOURCE]
    library.save(ID, "uploaded:clip.wav", "Title", "el", "asr", source,
                 processing_metadata={"warnings": ["Original warning."]})
    library.save(OTHER, "uploaded:other.wav", "Peer", "en", "asr",
                 [{"start": 0, "end": 1, "text": "ASCII peer"}])
    expected = "ASCII text\n" + SOURCE[0]["text"]
    if damage:
        invalid = {"UTF-8": "FF", "UTF-16le": "00D8", "UTF-16be": "D800"}[encoding]
        with library._transaction() as conn:
            if damage == "text":
                conn.execute(f"UPDATE transcripts SET plain_text=CAST(X'{invalid}' AS TEXT) WHERE id=?", (ID,))
            else:
                conn.execute("UPDATE transcripts SET plain_text=X'FF' WHERE id=?", (ID,))
    before = snapshot()
    record = library.get(ID)
    assert record["plain_text"] == expected
    assert record["segments"] == source
    warnings = record["processing_metadata"]["warnings"]
    assert warnings[0] == "Original warning."
    assert len(warnings) == (2 if damage else 1)
    if damage:
        assert "search text was unreadable" in warnings[1]
    assert library.get(OTHER)["plain_text"] == "ASCII peer"
    rows = {r["id"]: r["preview"] for r in library.list_items()}
    assert rows == {ID: expected, OTHER: "ASCII peer"}
    for query, identifier in (("ΑΘΉΝΑ", ID), ("ascii text", ID), ("ASCII PEER", OTHER)):
        assert [r["id"] for r in library.list_items(query)] == [identifier]
    assert snapshot() == before
