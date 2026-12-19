"""Edits must work for previously accepted metadata at its resource limits."""
import json

import pytest

import library
import library_backup


ID = "a" * 32
SEGMENTS = [{"start": 0, "end": 1, "text": "Καλημέρα", "speaker": "Αλίκη"}]
EDITED = [{**SEGMENTS[0], "text": "Καλησπέρα"}]


def metadata_at_limit(kind):
    if kind == "fields":
        return {f"p{i}": i for i in range(64)}
    if kind == "nodes":
        return {**{f"p{i}": [None] * 100 for i in range(10)}, "tail": [None] * 12}
    metadata = {**{f"p{i}": "x" * 4096 for i in range(7)}, "tail": ""}
    room = 32768 - len(json.dumps(metadata, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    metadata["tail"] = "α" * (room // 2) + "x" * (room % 2)
    return metadata


@pytest.mark.parametrize("kind", ["fields", "nodes", "bytes"])
def test_edit_and_backup_roundtrip_at_metadata_limit(tmp_path, monkeypatch, kind):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    metadata = metadata_at_limit(kind)
    library.save(ID, "uploaded:clip.wav", "Original", "el", "local_audio_ai", SEGMENTS,
                 {"en": [{"start": 0, "end": 1, "text": "Good morning"}]},
                 {"summary": "Greeting", "key_points": [], "chapters": []}, metadata)
    original = library.get(ID)
    backup, count = library_backup.make_backup()
    assert count == 1
    assert library.delete(ID)
    assert library_backup.restore_backup(backup)["imported"] == 1
    assert library.get(ID) == original

    revision = library.update_revision(ID, "Edited", EDITED, expected_updated_at=original["updated_at"])
    saved = library.get(ID)
    assert revision > original["updated_at"]
    assert saved["segments"] == EDITED
    assert saved["processing_metadata"] == {**metadata, "user_edited": True}
    assert saved["translations"] == {} and saved["summary"] is None
    assert library.list_page("ΚΑΛΗΣΠΈΡΑ")["items"][0]["id"] == ID
    with pytest.raises(library.EditConflict):
        library.update_revision(ID, "Stale", SEGMENTS, expected_updated_at=original["updated_at"])
    assert library.get(ID) == saved

    edited_backup, count = library_backup.make_backup()
    assert count == 1
    assert library.delete(ID)
    assert library_backup.restore_backup(edited_backup)["imported"] == 1
    assert library.get(ID) == saved
    assert library.update_revision(ID, "Again", EDITED, expected_updated_at=revision) > revision
    assert library.get(ID)["processing_metadata"] == saved["processing_metadata"]


@pytest.mark.parametrize("kind", ["fields", "nodes", "bytes"])
def test_marker_does_not_expand_budget_for_other_data(kind):
    metadata = metadata_at_limit(kind)
    with pytest.raises(ValueError):
        library._processing_metadata_json({**metadata, "extra": 1, "user_edited": True})
    with pytest.raises(ValueError):
        library._processing_metadata_json({**metadata, "user_edited": "true"})


def test_marker_does_not_exempt_nested_data_or_prohibited_fields():
    with pytest.raises(ValueError):
        library._processing_metadata_json({"nested": {**metadata_at_limit("fields"), "user_edited": True}})
    with pytest.raises(ValueError):
        library._processing_metadata_json({"user_edited": True, "api_key": "not allowed"})
    with pytest.raises(ValueError):
        library._processing_metadata_json({"user_edited": {"token": "not allowed"}})
    assert json.loads(library._processing_metadata_json({"user_edited": False})) == {"user_edited": False}
