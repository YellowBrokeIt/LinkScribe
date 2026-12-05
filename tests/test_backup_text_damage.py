"""Strict browser backups must report undecodable saved TEXT, never repair it."""
import io
import json
import sqlite3
import tempfile
import zipfile
from contextlib import closing

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import app
import library
import library_backup


def seed(monkeypatch, tmp_path, encoding="UTF-8"):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    with closing(sqlite3.connect(library.DB_FILE)) as conn, conn:
        conn.execute(f"PRAGMA encoding='{encoding}'")
        conn.execute("""CREATE TABLE transcripts (
            id TEXT PRIMARY KEY, source TEXT NOT NULL, title TEXT NOT NULL,
            language TEXT NOT NULL, method TEXT NOT NULL, segments TEXT NOT NULL,
            plain_text TEXT NOT NULL, translations TEXT NOT NULL, summary TEXT,
            highlights TEXT, processing_metadata TEXT NOT NULL,
            created_at REAL NOT NULL, updated_at REAL NOT NULL)""")
        for identifier in ("a" * 32, "b" * 32):
            conn.execute("INSERT INTO transcripts VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", (
                identifier, "uploaded:clip.wav", "Τίτλος 🌍", "el", "local_audio_ai",
                json.dumps([{"start": 0, "end": 1, "text": "Καλημέρα 🌍", "speaker": "Αλίκη"}], ensure_ascii=False),
                "Καλημέρα 🌍", json.dumps({"en": [{"start": 0, "end": 1, "text": "Good morning 🌍"}]}, ensure_ascii=False),
                json.dumps({"summary": "Καλημέρα", "key_points": ["Καλημέρα"], "chapters": [{"start": 0, "title": "Αρχή"}]}, ensure_ascii=False),
                None, json.dumps({"warnings": ["Ελληνικά"]}, ensure_ascii=False), 1.0, 1.0))


def raw_rows():
    with closing(sqlite3.connect(library.DB_FILE)) as conn:
        conn.text_factory = bytes
        return conn.execute("SELECT * FROM transcripts ORDER BY id").fetchall()


def client():
    application = FastAPI()
    application.get("/api/library/backup")(app.export_library_backup)
    return TestClient(application)


@pytest.mark.parametrize("column", ["source", "title", "language", "method", "segments", "plain_text",
                                     "translations", "summary", "highlights", "processing_metadata"])
def test_undecodable_text_conflict_no_partial_download(monkeypatch, tmp_path, column):
    seed(monkeypatch, tmp_path)
    with closing(sqlite3.connect(library.DB_FILE)) as conn, conn:
        conn.execute(f"UPDATE transcripts SET {column}=CAST(x'ff' AS TEXT) WHERE id=?", ("b" * 32,))
    before = raw_rows()
    streams = []
    original = tempfile.TemporaryFile

    def track(*args, **kwargs):
        stream = original(*args, **kwargs)
        streams.append(stream)
        return stream

    monkeypatch.setattr(app.tempfile, "TemporaryFile", track)
    with client() as site:
        response = site.get("/api/library/backup")
    assert response.status_code == 409
    assert "No records were changed" in response.json()["detail"]
    assert "local SQLite backup procedure" in response.json()["detail"]
    assert "content-disposition" not in response.headers
    assert streams and streams[-1].closed
    assert raw_rows() == before


@pytest.mark.parametrize("encoding", ["UTF-8", "UTF-16le", "UTF-16be"])
def test_healthy_unicode_archive(monkeypatch, tmp_path, encoding):
    seed(monkeypatch, tmp_path, encoding)
    before = raw_rows()
    with client() as site:
        response = site.get("/api/library/backup")
    assert response.status_code == 200
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        assert archive.testzip() is None
        records = json.loads(archive.read("transcripts.json"))["records"]
        assert len(records) == 2
        for record in records:
            assert record["title"] == "Τίτλος 🌍"
            assert record["segments"][0]["text"] == "Καλημέρα 🌍"
            assert record["segments"][0]["speaker"] == "Αλίκη"
            assert record["translations"]["en"][0]["text"] == "Good morning 🌍"
            assert record["summary"]["chapters"][0]["title"] == "Αρχή"
            assert record["processing_metadata"]["warnings"] == ["Ελληνικά"]
    assert raw_rows() == before


def test_unrelated_sql_error_propagates(monkeypatch, tmp_path):
    seed(monkeypatch, tmp_path)
    original = library._connect

    def denied():
        conn = original()
        conn.set_authorizer(lambda action, *_: sqlite3.SQLITE_DENY if action == sqlite3.SQLITE_SELECT else sqlite3.SQLITE_OK)
        return conn

    monkeypatch.setattr(library, "_connect", denied)
    with pytest.raises(sqlite3.DatabaseError):
        library_backup.make_backup()
