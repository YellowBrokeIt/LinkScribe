"""Damaged batch options must not hide durable history or other pending work."""
import sqlite3

import pytest

import batch_store
import library


OPTIONS = {"mode": "audio", "language": "el", "title": "Ελληνικά"}
BAD, GOOD = "a" * 32, "b" * 32


@pytest.mark.parametrize("encoding", ["UTF-8", "UTF-16le", "UTF-16be"])
@pytest.mark.parametrize("damage", ["{", "[]", "null", b"\xff", "invalid-text", "deep", "duplicate", "nested-duplicate", "escaped-duplicate", "valid-blob"])
def test_damaged_options_isolate_batch_reads(monkeypatch, tmp_path, encoding, damage):
    db = tmp_path / "journal.sqlite3"
    with sqlite3.connect(db) as conn:
        conn.execute(f"PRAGMA encoding='{encoding}'")
    monkeypatch.setattr(library, "DB_FILE", db)
    for batch_id in (BAD, GOOD):
        batch_store.create(batch_id, [{"id": batch_id[0] * 31 + "1",
            "source": "https://vimeo.com/12345671", "title": "Καλημέρα"}], OPTIONS)
    original_bad = batch_store.get(BAD)
    original_good = batch_store.get(GOOD)
    with library._transaction() as conn:
        if damage == "invalid-text":
            # Invalid TEXT, not a BLOB with a different SQLite storage type.
            conn.execute("UPDATE batch_queue SET options=CAST(? AS TEXT) WHERE id=?",
                         (b"\xff", BAD))
        else:
            if damage == "deep":
                damage = "[" * 2000 + "0" + "]" * 2000
            elif damage == "duplicate":
                damage = '{"mode":"captions","mode":"audio","language":"el"}'
            elif damage == "nested-duplicate":
                damage = '{"mode":"audio","language":"el","extra":{"x":1,"x":2}}'
            elif damage == "escaped-duplicate":
                damage = r'{"mode":"captions","m\u006fde":"audio","language":"el"}'
            elif damage == "valid-blob":
                damage = b'{"mode":"audio","language":"el"}'
            conn.execute("UPDATE batch_queue SET options=? WHERE id=?", (damage, BAD))

    def raw():
        with library._transaction() as conn:
            return ([tuple(row) for row in conn.execute(
                "SELECT id, typeof(options), hex(options), status, created_at, updated_at "
                "FROM batch_queue ORDER BY id")],
                [tuple(row) for row in conn.execute("SELECT * FROM batch_queue_items ORDER BY job_id")])

    before = raw()
    expected = {**original_bad, "options": None}
    assert batch_store.get(BAD) == expected
    assert batch_store.get(GOOD) == original_good
    for read in (batch_store.unfinished, batch_store.recent):
        assert {item["id"]: item for item in read()} == {BAD: expected, GOOD: original_good}
    with batch_store.archive_snapshot(BAD) as (stored, _):
        assert stored == expected
    with batch_store.archive_snapshot(GOOD) as (stored, _):
        assert stored == original_good
    assert raw() == before
