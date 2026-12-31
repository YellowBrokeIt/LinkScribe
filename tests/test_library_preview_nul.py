"""Saved text containing NUL is supported; library previews must not truncate it."""
import sqlite3

import pytest
from fastapi.testclient import TestClient

import app
import library

ID = "a" * 32
OTHER = "b" * 32


@pytest.fixture(params=["UTF-8", "UTF-16le", "UTF-16be"])
def client(tmp_path, monkeypatch, request):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    with sqlite3.connect(library.DB_FILE) as db:
        db.execute(f"PRAGMA encoding='{request.param}'")
        db.execute("CREATE TABLE encoding_marker (value INTEGER)")
    return TestClient(app.app)


def save(text):
    library.save(ID, "uploaded:meeting.wav", "Meeting", "el", "asr",
                 [{"start": 0, "end": 2, "text": text}])
    library.save(OTHER, "uploaded:other.wav", "Other", "en", "asr",
                 [{"start": 0, "end": 2, "text": "Unrelated peer"}])


def snapshot():
    with library._transaction() as db:
        return [tuple(row) for row in db.execute("SELECT id,hex(segments),hex(plain_text),updated_at FROM transcripts ORDER BY id")]


@pytest.mark.parametrize("text", ["Greek intro\x00Καλημέρα κόσμε and English follow-up",
    "\x00Καλημέρα κόσμε and English follow-up", "🎙" * 145 + "\x00Καλημέρα κόσμε and English follow-up"])
def test_preview_contains_prefix_and_search_matches_full_text(client, text):
    save(text)
    before = snapshot()
    for query in ("", "ΚΑΛΗΜΕΡΑ", "follow-up"):
        response = client.get("/api/library", params={"q": query})
        assert response.status_code == 200
        row = next(item for item in response.json()["items"] if item["id"] == ID)
        assert row["preview"] == text[:180]
    assert library.get(ID)["plain_text"] == text
    assert snapshot() == before


def test_invalid_cache_fallback_preserves_preview_and_search(client):
    text = "Intro\x00Καλημέρα κόσμε"
    save(text)
    with library._transaction() as db:
        db.execute("UPDATE transcripts SET plain_text=X'FF' WHERE id=?", (ID,))
    before = snapshot()
    response = client.get("/api/library", params={"q": "ΚΑΛΗΜΕΡΑ"})
    assert response.status_code == 200
    assert [(row["id"], row["preview"]) for row in response.json()["items"]] == [(ID, text)]
    assert snapshot() == before


def test_ordinary_preview_still_bounded_by_unicode_characters(client):
    text = "🎙ά" * 100 + "tail"
    save(text)
    response = client.get("/api/library", params={"q": "tail"})
    assert response.status_code == 200
    assert [(row["id"], row["preview"]) for row in response.json()["items"]] == [(ID, text[:180])]
