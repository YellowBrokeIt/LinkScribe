import sqlite3

import pytest

import library


SEGMENTS = [{"start": 0, "end": 1, "text": "Καλημέρα κόσμε"}]


@pytest.fixture
def tracked(tmp_path, monkeypatch):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    real_connect = sqlite3.connect
    connections = []

    def connect(*args, **kwargs):
        connection = real_connect(*args, **kwargs)
        connections.append(connection)
        return connection

    monkeypatch.setattr(library.sqlite3, "connect", connect)
    yield connections, real_connect
    for connection in connections:
        connection.close()


def assert_closed(connections):
    assert connections
    for connection in connections:
        with pytest.raises(sqlite3.ProgrammingError, match="closed"):
            connection.execute("SELECT 1")


def save():
    library.save("a", "upload", "Greek", "el", "speech", SEGMENTS)


def test_successful_library_operations_close_connections(tracked):
    connections, _ = tracked
    save()
    record = library.get("a")
    assert record["segments"] == SEGMENTS
    assert library.list_page("ΚΑΛΗΜΈΡΑ")["items"][0]["id"] == "a"
    assert library.get_processing_warnings(["a"]) == {"a": []}
    assert library.update_revision("a", "Edited", SEGMENTS, expected_updated_at=record["updated_at"])
    assert library.get("a")["title"] == "Edited"
    assert library.delete("a")
    assert library.get("a") is None
    assert_closed(connections)


def test_early_return_closes_connection(tracked):
    connections, _ = tracked
    assert library.set_highlights("missing", {}) is False
    assert library.update_revision("missing", "Title", SEGMENTS) is None
    assert library.delete("missing") is False
    assert_closed(connections)


def test_conflict_closes_connection_and_preserves_record(tracked):
    connections, _ = tracked
    save()
    with pytest.raises(library.EditConflict):
        library.update_revision("a", "Wrong", SEGMENTS, expected_updated_at=-1)
    assert library.get("a")["title"] == "Greek"
    assert_closed(connections)


def test_failed_initialization_closes_connection(tracked):
    connections, _ = tracked
    original = b"not a SQLite database\n" * 100
    library.DB_FILE.write_bytes(original)
    with pytest.raises(sqlite3.DatabaseError):
        library.list_page()
    assert library.DB_FILE.read_bytes() == original
    assert_closed(connections)


def test_failed_batch_title_update_rolls_back_and_closes(tracked):
    connections, real_connect = tracked
    save()
    connection = real_connect(library.DB_FILE)
    try:
        with connection:
            connection.execute("CREATE TABLE batch_queue_items (title TEXT, updated_at REAL, library_id TEXT, job_id TEXT, status TEXT NOT NULL DEFAULT 'done', error TEXT NOT NULL DEFAULT '', source TEXT NOT NULL DEFAULT 'upload')")
            connection.execute("INSERT INTO batch_queue_items (title,updated_at,library_id,job_id) VALUES ('Greek', 1, 'a', 'a')")
            connection.execute("CREATE TRIGGER reject_title BEFORE UPDATE ON batch_queue_items BEGIN SELECT RAISE(ABORT, 'blocked'); END")
        with pytest.raises(sqlite3.IntegrityError, match="blocked"):
            library.update_revision("a", "Wrong", SEGMENTS)
        assert connection.execute("SELECT title FROM transcripts WHERE id='a'").fetchone()[0] == "Greek"
        assert connection.execute("SELECT title FROM batch_queue_items").fetchone()[0] == "Greek"
        assert_closed(connections)
    finally:
        connection.close()
