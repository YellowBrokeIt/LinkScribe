"""Saved outputs and newly recognized records require a confirmed atomic write."""
from copy import deepcopy
import sqlite3

import pytest

import library
import library_backup
from source_highlights import select_highlights

TARGET = "a" * 32
OTHER = "b" * 32
SOURCE = [{"start": 0.0, "end": 3.0, "text": "Πρώτο σημαντικό σημείο.", "speaker": "Speaker 1"},
          {"start": 3.0, "end": 6.0, "text": "Η τελική απόφαση.", "speaker": "Speaker 2"}]
TRANSLATED = [{**s, "text": t} for s, t in zip(SOURCE, ("First important point.", "The final decision."))]
SUMMARY = {"summary": "Two points and a decision.", "key_points": ["First point.", "Final decision."],
           "chapters": [{"start": 0.0, "title": "First"}, {"start": 3.0, "title": "Decision"}]}


def save(identifier):
    library.save(identifier, "uploaded:owned.wav", "Owned recording", "el", "local_audio_ai", deepcopy(SOURCE))


def perform(operation, revision):
    if operation == "save":
        save(TARGET)
    elif operation == "highlights":
        return library.set_highlights_revision(TARGET, select_highlights(SOURCE), expected_updated_at=revision)
    else:
        return library.add_generated_enhancement(TARGET, operation,
                                                 SUMMARY if operation == "summary" else TRANSLATED,
                                                 expected_updated_at=revision)


@pytest.mark.parametrize("operation", ["save", "highlights", "summary", "en"])
@pytest.mark.parametrize("defect", ["ignore", "delete_other", "nested_update", "audit"])
def test_protected_generated_write(tmp_path, monkeypatch, operation, defect):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    save(OTHER)
    if operation != "save":
        save(TARGET)
    before = library.get(TARGET)
    other_before = library.get(OTHER)
    revision = before["updated_at"] if before else None
    action = "INSERT" if operation == "save" else "UPDATE"
    with sqlite3.connect(library.DB_FILE) as conn:
        conn.execute("CREATE TABLE audit (record_id TEXT)")
        if defect == "ignore":
            body = "INSERT INTO audit VALUES (NEW.id); SELECT RAISE(IGNORE);"
        elif defect == "delete_other":
            body = f"DELETE FROM transcripts WHERE id='{OTHER}';"
        elif defect == "nested_update":
            body = "INSERT INTO audit VALUES (NEW.id);"
            conn.execute(f"CREATE TRIGGER nested AFTER INSERT ON audit BEGIN UPDATE transcripts SET title='Wrong' WHERE id='{OTHER}'; END")
        else:
            body = "INSERT INTO audit VALUES (NEW.id);"
        conn.execute(f"CREATE TRIGGER observed BEFORE {action} ON transcripts WHEN NEW.id='{TARGET}' BEGIN {body} END")
    if defect == "audit":
        receipt = perform(operation, revision)
        saved = library.get(TARGET)
        assert saved is not None
        if operation != "save":
            assert saved["updated_at"] == receipt > revision
            assert saved["highlights"] == select_highlights(SOURCE) if operation == "highlights" else True
            if operation == "summary":
                assert saved["summary"] == SUMMARY
            elif operation == "en":
                assert saved["translations"] == {"en": TRANSLATED}
        with sqlite3.connect(library.DB_FILE) as conn:
            assert conn.execute("SELECT record_id FROM audit").fetchall() == [(TARGET,)]
        archive, count = library_backup.make_backup()
        assert count == 2
        monkeypatch.setattr(library, "DB_FILE", tmp_path / "restored.sqlite3")
        assert library_backup.restore_backup(archive)["imported"] == 2
        assert library.get(TARGET) == saved
    else:
        with pytest.raises(library.EditConflict, match="No records were changed"):
            perform(operation, revision)
        assert library.get(TARGET) == before
        with sqlite3.connect(library.DB_FILE) as conn:
            assert conn.execute("SELECT record_id FROM audit").fetchall() == []
    assert library.get(OTHER) == other_before
