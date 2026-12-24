"""Do not edit or derive highlights from an ambiguous mandatory source."""
import sqlite3

import pytest
from fastapi.testclient import TestClient

import app
import library
from source_highlights import select_highlights

ID = "a" * 32
OTHER = "b" * 32
SOURCE = [{"start": 0, "end": 2, "text": "Αρχικό κείμενο."}]
CHANGED = [{**SOURCE[0], "text": "Νέο κείμενο."}]


@pytest.fixture
def saved(tmp_path, monkeypatch):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    monkeypatch.setattr(app, "jobs", {})
    for identifier in (ID, OTHER):
        library.save(identifier, "uploaded:clip.wav", "Original", "el", "local_audio_ai", SOURCE)
    return library.get(ID)["updated_at"]


def damage(raw):
    with library._transaction() as conn:
        if raw is None:
            conn.execute("UPDATE transcripts SET segments=CAST(X'FF' AS TEXT) WHERE id=?", (ID,))
        else:
            conn.execute("UPDATE transcripts SET segments=? WHERE id=?", (raw, ID))


def snapshot():
    with library._transaction() as conn:
        return [tuple(row) for row in conn.execute(
            "SELECT id,title,updated_at,hex(segments),hex(plain_text),hex(translations),"
            "hex(summary),hex(highlights),hex(processing_metadata) FROM transcripts ORDER BY id")]


@pytest.mark.parametrize("raw", [
    '[{"start":0,"end":2,"text":"conflicting","text":"Αρχικό κείμενο."}]',
    '[{"start":0,"end":2,"text":"Αρχικό κείμενο.","extra":NaN}]',
    r'[{"start":0,"end":2,"text":"\ud800"}]',
    '[{"text":"missing timestamps"}]', '[]', '{}', None,
])
def test_source_damage_refused_by_read_and_mutations(saved, raw):
    highlights = select_highlights(SOURCE, source_language="el")
    damage(raw)
    before = snapshot()
    for call in (lambda: library.get(ID),
                 lambda: library.update_revision(ID, "Rename", SOURCE, expected_updated_at=saved),
                 lambda: library.update_revision(ID, "Edit", CHANGED, expected_updated_at=saved),
                 lambda: library.set_highlights(ID, highlights)):
        with pytest.raises(library.UnreadableTranscript, match="record was not changed"):
            call()
        assert snapshot() == before
    client = TestClient(app.app)
    url = f"/api/library/{ID}"
    for response in (client.get(url), client.get(url + "/download/txt"),
                     client.get(url + "/download/zip"),
                     client.put(url, json={"title": "Edit", "segments": CHANGED,
                                           "expected_updated_at": saved}),
                     client.post(url + "/highlights")):
        assert response.status_code == 409, response.text
        assert "record was not changed" in response.json()["detail"]
    assert client.get(f"/api/library/{OTHER}").json()["segments"] == SOURCE
    assert snapshot() == before


def test_edit_rechecks_source_in_write_transaction(saved, monkeypatch):
    original = library.update_revision
    def corrupt_after_read(*args, **kwargs):
        damage('[{"start":0,"end":2,"text":"conflicting","text":"Αρχικό κείμενο."}]')
        return original(*args, **kwargs)
    monkeypatch.setattr(library, "update_revision", corrupt_after_read)
    response = TestClient(app.app).put(f"/api/library/{ID}", json={
        "title": "Edit", "segments": CHANGED, "expected_updated_at": saved})
    assert response.status_code == 409, response.text
    with library._transaction() as conn:
        row = conn.execute("SELECT title,updated_at,segments FROM transcripts WHERE id=?", (ID,)).fetchone()
        assert row["title"] == "Original" and row["updated_at"] == saved
        assert '"text":"conflicting"' in row["segments"]


def test_unrelated_sqlite_failure_not_misclassified(saved, monkeypatch):
    class BrokenConnection:
        def execute(self, *_):
            raise sqlite3.OperationalError("database is locked")
    with pytest.raises(sqlite3.OperationalError, match="database is locked"):
        library._select_record(BrokenConnection(), ID)
