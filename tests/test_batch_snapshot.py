"""Exercise batch reads against concurrent writes in real SQLite WAL mode."""
import sqlite3

import pytest

import batch_store
import library


@pytest.fixture
def journal(monkeypatch, tmp_path):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    for index in range(3):
        batch_store.create(f"batch-{index}", [{"id": f"job-{index}",
            "source": "https://vimeo.com/123456", "title": "Καλημέρα"}], {"mode": "audio"})


@pytest.mark.parametrize("kind", ["get", "recent", "unfinished"])
def test_batch_reads_use_consistent_snapshot(journal, monkeypatch, kind):
    connect = library._connect
    changed = []
    connections = []

    def interleave(sql):
        if "FROM batch_queue_items" not in sql or changed:
            return
        # A second WAL connection commits a new state between the reader's
        # parent SELECT and child SELECT. No sleeps or thread scheduling.
        with sqlite3.connect(library.DB_FILE) as writer:
            writer.execute("UPDATE batch_queue SET status='error'")
            writer.execute("UPDATE batch_queue_items SET status='error',error='Source unavailable'")
        changed.append(True)

    def observed_connect():
        conn = connect()
        connections.append(conn)
        conn.set_trace_callback(interleave)
        return conn

    monkeypatch.setattr(library, "_connect", observed_connect)
    def read():
        if kind == "get":
            return [batch_store.get("batch-0")]
        return getattr(batch_store, kind)()

    records = read()
    assert changed == [True]
    assert len(records) == (1 if kind == "get" else 3)
    assert all(record["status"] == record["jobs"][0]["status"] == "queued" for record in records)
    assert all(record["jobs"][0]["title"] == "Καλημέρα" and record["options"] == {"mode": "audio"}
               for record in records)
    assert len(connections) == 1
    # The following read sees the committed change, rather than a stale cache.
    later = read()
    if kind == "unfinished":
        assert later == []
    else:
        assert all(record["status"] == record["jobs"][0]["status"] == "error"
                   and record["jobs"][0]["error"] == "Source unavailable" for record in later)


def test_recent_limits_order_and_missing_batch(journal):
    assert batch_store.get("missing") is None
    assert [item["id"] for item in batch_store.recent(2)] == ["batch-2", "batch-1"]
    assert [item["id"] for item in batch_store.recent(0)] == ["batch-2"]
    assert [item["id"] for item in batch_store.unfinished()] == ["batch-0", "batch-1", "batch-2"]
