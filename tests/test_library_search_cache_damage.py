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
