"""Corrupt SQLite timestamps must not poison library pagination or JSON reads."""
import json
import sqlite3

import pytest

import library

SOURCE = [{"start": 0, "end": 2, "text": "Ελληνικά"}]
IDS = [c * 32 for c in "abcde"]


@pytest.mark.parametrize("encoding", ["UTF-8", "UTF-16le", "UTF-16be"])
@pytest.mark.parametrize("field", ["created_at", "updated_at"])
@pytest.mark.parametrize("damage", ["native-text", "broken", b"12", b"\xff", float("inf"), float("-inf"), -1.0])
def test_bad_timestamps_remain_visible_without_rewriting(tmp_path, monkeypatch, encoding, field, damage):
    db = tmp_path / "library.sqlite3"
    monkeypatch.setattr(library, "DB_FILE", db)
    with sqlite3.connect(db) as conn:
        conn.execute(f"PRAGMA encoding='{encoding}'")
        conn.execute("CREATE TABLE encoding_marker (id INTEGER)")
    for identifier, ts in zip(IDS, [0, 10, 10, 20, 30]):
        monkeypatch.setattr(library.time, "time", lambda ts=ts: ts)
        library.save(identifier, "uploaded:a.wav", "Τίτλος", "el", "asr", SOURCE)
    with library._transaction() as conn:
        if damage == "native-text":
            raw = {"UTF-8": "ff", "UTF-16le": "00d8", "UTF-16be": "d800"}[encoding]
            conn.execute(f"UPDATE transcripts SET {field}=CAST(X'{raw}' AS TEXT) WHERE id IN (?,?)", IDS[-2:])
        else:
            conn.execute(f"UPDATE transcripts SET {field}=? WHERE id IN (?,?)", (damage, *IDS[-2:]))

    def snapshot():
        with library._transaction() as conn:
            return [tuple(row) for row in conn.execute(
                "SELECT id,typeof(created_at),hex(CAST(created_at AS BLOB)),"
                "typeof(updated_at),hex(CAST(updated_at AS BLOB)),title FROM transcripts ORDER BY id")]

    original = snapshot()
    expected = [IDS[i] for i in ([2,1,0,4,3] if field == "created_at" else [4,3,2,1,0])]
    for query in ("", "ΕΛΛΗΝΙΚΆ"):
        for limit in (1, 2, 100):
            before = None
            seen = []
            for _ in range(10):
                page = library.list_page(query, limit, before=before)
                json.dumps(page, allow_nan=False)
                for item in page["items"]:
                    assert (item[field] is None) == (item["id"] in IDS[-2:])
                    seen.append(item["id"])
                cursor = page["next_cursor"]
                if cursor is None:
                    break
                before = cursor["created_at"], cursor["id"]
            assert seen == expected
    for identifier in IDS[-2:]:
        item = library.get(identifier)
        assert item[field] is None
        assert item["segments"] == SOURCE
        assert any("unreadable" in warning for warning in item["processing_metadata"]["warnings"])
        json.dumps(item, allow_nan=False)
        if field == "updated_at":
            with pytest.raises(library.EditConflict, match="revision is damaged"):
                library.update_revision(identifier, "Changed", SOURCE)
            with pytest.raises(library.EditConflict, match="revision is damaged"):
                library.append_processing_warning(identifier, "New warning")
    assert snapshot() == original
