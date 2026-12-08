"""Indexed library seeks retain ordering, migration safety and one read snapshot."""
import sqlite3
from contextlib import contextmanager

import pytest

import library


def _rows(connection):
    return [tuple(row) for row in connection.execute("SELECT * FROM transcripts ORDER BY id")]


def _insert(connection, identifier, stamp, title="Τίτλος", plain="Ελληνικά"):
    connection.execute(
        "INSERT INTO transcripts(id,source,title,language,method,segments,plain_text,created_at,updated_at) "
        "VALUES (?,?,?,?,?,?,?,?,?)",
        (identifier, "uploaded:a.wav", title, "el", "asr", '[{"start":0,"end":1,"text":"Ελληνικά"}]',
         plain, stamp, 1))


@pytest.mark.parametrize("encoding", ["UTF-8", "UTF-16le", "UTF-16be"])
def test_seek_index_migrates_and_keeps_all_pages(tmp_path, monkeypatch, encoding):
    db = tmp_path / "library.sqlite3"
    monkeypatch.setattr(library, "DB_FILE", db)
    with sqlite3.connect(db) as connection:
        connection.execute(f"PRAGMA encoding='{encoding}'")
        connection.execute("CREATE TABLE encoding_marker (id INTEGER)")
    with library._transaction() as connection:
        # Emulate an existing database without the new additive index.
        connection.execute("DROP INDEX idx_transcripts_seek")
        expected = []
        for i in range(157):
            identifier = f"{i:032x}"
            stamp = i // 5 if i % 7 else "broken"
            title = "Τίτλος" if i % 2 else "Other"
            plain = "Ελληνικά" if i % 3 else "English"
            _insert(connection, identifier, stamp, title, plain)
            expected.append((stamp if isinstance(stamp, int) else -1, identifier, title, plain))
        original = _rows(connection)
    with library._transaction() as connection:
        assert _rows(connection) == original
        assert any(row[1] == "idx_transcripts_seek" for row in connection.execute("PRAGMA index_list(transcripts)"))
        key = library._creation_seek_sql()
        for where, args, order in ((f"{key} = ? AND id < ?", (10, "f" * 32), "id DESC"),
                                   (f"{key} < ?", (10,), f"{key} DESC, id DESC")):
            plan = connection.execute(f"EXPLAIN QUERY PLAN SELECT id, created_at FROM transcripts WHERE {where} "
                                      f"ORDER BY {order} LIMIT 51", args).fetchall()
            assert any("SEARCH" in row[3] and "idx_transcripts_seek" in row[3] for row in plan)
    for query in ("", "ΕΛΛΗΝΙΚΆ", "τίτλος", "English", "missing"):
        expected_ids = [identifier for _, identifier, title, plain in sorted(expected, reverse=True)
                        if query.casefold() in title.casefold() or query.casefold() in plain.casefold()]
        for limit in (1, 2, 7, 50, 100):
            before, seen = None, []
            for _ in range(158):
                page = library.list_page(query, limit, before=before)
                seen.extend(item["id"] for item in page["items"])
                cursor = page["next_cursor"]
                if cursor is None:
                    break
                before = cursor["created_at"], cursor["id"]
            else:
                pytest.fail("pagination did not terminate")
            assert seen == expected_ids
    with library._transaction() as connection:
        assert _rows(connection) == original


def test_two_seek_ranges_share_a_snapshot(tmp_path, monkeypatch):
    db = tmp_path / "library.sqlite3"
    monkeypatch.setattr(library, "DB_FILE", db)
    with library._transaction() as connection:
        for identifier, stamp in (("a" * 32, 1), ("b" * 32, 10), ("c" * 32, 10)):
            _insert(connection, identifier, stamp)
    real_transaction = library._transaction
    inserted = []

    @contextmanager
    def interleaved_transaction():
        with real_transaction() as reader:
            def trace(sql):
                if "FROM transcripts WHERE" in sql and "END, -1) < 10" in sql and not inserted:
                    with sqlite3.connect(db, timeout=1) as writer:
                        _insert(writer, "e" * 32, 5)
                    inserted.append(True)
            reader.set_trace_callback(trace)
            try:
                yield reader
            finally:
                reader.set_trace_callback(None)

    monkeypatch.setattr(library, "_transaction", interleaved_transaction)
    page = library.list_page(limit=10, before=(10, "d" * 32))
    assert inserted == [True]
    assert [item["id"] for item in page["items"]] == [c * 32 for c in "cba"]
    monkeypatch.setattr(library, "_transaction", real_transaction)
    page = library.list_page(limit=10, before=(10, "d" * 32))
    assert [item["id"] for item in page["items"]] == [c * 32 for c in "cbea"]
