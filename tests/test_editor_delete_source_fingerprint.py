"""A stale editor cannot delete a same-ID recording with another source."""
import hashlib
import sqlite3

import pytest

import batch_store
import library

ID = "1" * 32
BATCH = "2" * 32
ORIGINAL = "https://vimeo.com/1"
REPLACEMENT = "https://vimeo.com/2?name=Ελληνικά"


def digest(source):
    return hashlib.sha256(source.encode("utf-8")).hexdigest()


@pytest.fixture(params=["UTF-8", "UTF-16le", "UTF-16be"])
def saved(request, monkeypatch, tmp_path):
    path = tmp_path / "library.sqlite3"
    with sqlite3.connect(path) as db:
        db.execute(f"PRAGMA encoding='{request.param}'")
        db.execute("CREATE TABLE encoding_control (id INTEGER)")
    monkeypatch.setattr(library, "DB_FILE", path)
    batch_store.create(BATCH, [{"id": ID, "source": ORIGINAL, "title": "Original"}], {})
    library.save(ID, ORIGINAL, "Original", "en", "local_audio_ai", [{"start": 0, "end": 1, "text": "Hello"}])
    batch_store.mark_item(ID, "done", title="Original", library_id=ID)
    return path


def snapshot(path):
    with sqlite3.connect(path) as db:
        return (db.execute("SELECT id, CAST(source AS BLOB), title, segments, updated_at FROM transcripts").fetchall(),
                db.execute("SELECT job_id,status,error,library_id,updated_at FROM batch_queue_items").fetchall())


def test_stale_editor_preserves_replacement_and_receipt(saved):
    with sqlite3.connect(saved) as db:
        db.execute("UPDATE transcripts SET source=?, title=? WHERE id=?", (REPLACEMENT, "Other", ID))
    before = snapshot(saved)
    with pytest.raises(batch_store.DeletionConflict):
        batch_store.delete_library_record(ID, expected_source_fingerprint=digest(ORIGINAL))
    assert snapshot(saved) == before
    assert batch_store.delete_library_record(ID, expected_source_fingerprint=digest(REPLACEMENT))
    assert snapshot(saved)[0] == []
    assert snapshot(saved)[1][0][2] == batch_store.SOURCE_MISMATCH_ERROR


def test_matching_source_retains_normal_removal_receipt(saved):
    assert batch_store.delete_library_record(ID, expected_source_fingerprint=digest(ORIGINAL))
    rows, journal = snapshot(saved)
    assert rows == []
    assert journal[0][1:4] == ("error", batch_store.REMOVED_ERROR, "")
    assert not batch_store.delete_library_record(ID, expected_source_fingerprint=digest(ORIGINAL))


def test_malformed_native_source_cannot_match_fingerprint(saved):
    with sqlite3.connect(saved) as db:
        db.execute("UPDATE transcripts SET source=? WHERE id=?", (sqlite3.Binary(ORIGINAL.encode()), ID))
    before = snapshot(saved)
    with pytest.raises(batch_store.DeletionConflict):
        batch_store.delete_library_record(ID, expected_source_fingerprint=digest(ORIGINAL))
    assert snapshot(saved) == before
    # Legacy independent cleanup remains supported, with honest journal receipt.
    assert batch_store.delete_library_record(ID)
    assert snapshot(saved)[1][0][2] == batch_store.UNVERIFIED_REMOVAL_ERROR


def test_wrong_fingerprint_leaves_matching_record_unchanged(saved):
    before = snapshot(saved)
    with pytest.raises(batch_store.DeletionConflict):
        batch_store.delete_library_record(ID, expected_source_fingerprint="not-a-fingerprint")
    assert snapshot(saved) == before


def test_legacy_delete_remains_compatible(saved):
    assert batch_store.delete_library_record(ID)
    assert snapshot(saved)[0] == []
    assert snapshot(saved)[1][0][2] == batch_store.REMOVED_ERROR
