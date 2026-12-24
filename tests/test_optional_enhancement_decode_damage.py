"""Unreadable optional JSON must not hide otherwise intact source text."""
import io
import json
import sqlite3
import zipfile

import pytest
from fastapi.testclient import TestClient

import app
import batch_store
import library

ID = "a" * 32
OTHER = "b" * 32
BATCH = "c" * 32
SEGMENTS = [{"start": 0, "end": 2, "text": "Καλημέρα 🌍", "speaker": "Αλίκη"}]
TRANSLATIONS = {"en": [{**SEGMENTS[0], "text": "Good morning 🌍"}]}
SUMMARY = {"summary": "Greeting.", "key_points": ["Greeting."],
           "chapters": [{"start": 0, "title": "Greeting"}]}
WARN = "Original processing warning."
NOTICES = {
    "translations": "Saved translations could not be decoded; the original transcript and stored data are retained.",
    "summary": "Saved summary could not be decoded; the original transcript and stored data are retained.",
}


def seed(tmp_path, monkeypatch, encoding="UTF-8"):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    monkeypatch.setattr(app, "DATA_DIR", tmp_path / "jobs")
    with sqlite3.connect(library.DB_FILE) as conn:
        conn.execute(f"PRAGMA encoding='{encoding}'")
        conn.execute("CREATE TABLE encoding_probe (value TEXT)")
    items = []
    for identifier in (ID, OTHER):
        source = "uploaded:clip.wav"
        library.save(identifier, source, "Greeting", "el", "local_audio_ai", SEGMENTS,
                     TRANSLATIONS, SUMMARY, {"warnings": [WARN]})
        items.append({"id": identifier, "source": source, "title": "Greeting"})
    batch_store.create(BATCH, items, {})
    for identifier in (ID, OTHER):
        batch_store.mark_item(identifier, "done", library_id=identifier)
    batch_store.mark_batch(BATCH, "done")


def snapshot():
    with library._transaction() as conn:
        return ([tuple(row) for row in conn.execute("SELECT id,hex(translations),hex(summary),"
                 "hex(segments),hex(processing_metadata),updated_at FROM transcripts ORDER BY id")],
                [tuple(row) for row in conn.execute("SELECT * FROM batch_queue_items ORDER BY position")])


@pytest.mark.parametrize("column", ["translations", "summary"])
@pytest.mark.parametrize("damage", ["invalid-text", "invalid-blob", "syntax", "depth",
                                     "surrogate-value", "surrogate-key", "nan", "infinity",
                                     "overflow", "duplicate", "empty", "wrong-root",
                                     "wrong-child", "wrong-timing"])
def test_source_and_healthy_enhancement_survive(tmp_path, monkeypatch, column, damage):
    seed(tmp_path, monkeypatch)
    with library._transaction() as conn:
        if damage == "invalid-text":
            conn.execute(f"UPDATE transcripts SET {column}=CAST(X'FF' AS TEXT) WHERE id=?", (ID,))
        else:
            # Exercise invalid but Python-decodable values inside otherwise
            # renderable enhancements, including fields unused by text export.
            valid = TRANSLATIONS if column == "translations" else SUMMARY
            encoded = json.dumps(valid, ensure_ascii=True)
            raw = {"invalid-blob": sqlite3.Binary(b"\xff"), "syntax": "{",
                   "depth": "[" * 10000 + "]" * 10000,
                   "surrogate-value": encoded[:-1] + r', "extra": ["\ud800"]}',
                   "surrogate-key": encoded[:-1] + r', "\udfff": "value"}',
                   "nan": encoded[:-1] + ', "extra": NaN}',
                   "infinity": encoded[:-1] + ', "extra": -Infinity}',
                   "overflow": encoded[:-1] + ', "extra": 1e999}',
                   "duplicate": encoded[:-1] + ', "extra": 1, "extra": 2}',
                   "empty": "", "wrong-root": "[]",
                   "wrong-child": '{"en":null}' if column == "translations" else '{"summary":"missing chapters"}',
                   "wrong-timing": json.dumps({"en": [{**SEGMENTS[0], "start": 1}]} if column == "translations" else {**SUMMARY, "chapters": [{"start": 1, "title": "Wrong"}]})}[damage]
            conn.execute(f"UPDATE transcripts SET {column}=? WHERE id=?", (raw, ID))
    before = snapshot()
    notice = NOTICES[column] if not damage.startswith("wrong-") else (
        f"Saved {column} could not be decoded as a valid enhancement; the original transcript and stored data are retained.")
    record = library.get(ID)
    assert record["segments"] == SEGMENTS
    assert record["translations"] == ({} if column == "translations" else TRANSLATIONS)
    assert record["summary"] == (None if column == "summary" else SUMMARY)
    assert record["processing_metadata"]["warnings"] == [WARN, notice]
    assert library.get(OTHER)["processing_metadata"]["warnings"] == [WARN]
    with batch_store.archive_snapshot(BATCH) as (_, read):
        assert read(ID) == record
    with TestClient(app.app) as client:
        detail = client.get(f"/api/library/{ID}")
        assert detail.status_code == 200 and detail.json() == record
        search = client.get("/api/library", params={"q": "ΚΑΛΗΜΈΡΑ"})
        assert {item["id"] for item in search.json()["items"]} == {ID, OTHER}
        txt = client.get(f"/api/library/{ID}/download/txt")
        assert txt.status_code == 200 and "Καλημέρα 🌍" in txt.text
        missing = "translation_txt" if column == "translations" else "summary_json"
        healthy = "summary_json" if column == "translations" else "translation_txt"
        assert client.get(f"/api/library/{ID}/download/{missing}").status_code == 404
        assert client.get(f"/api/library/{ID}/download/{healthy}").status_code == 200
        single = client.get(f"/api/library/{ID}/download/zip")
        with zipfile.ZipFile(io.BytesIO(single.content)) as archive:
            assert archive.testzip() is None
            assert notice in json.loads(archive.read("transcript.json"))["processing_metadata"]["warnings"]
            assert ("translation_en.txt" in archive.namelist()) == (column != "translations")
            assert ("summary.json" in archive.namelist()) == (column != "summary")
        batch = client.get(f"/api/batches/{BATCH}/download")
        with zipfile.ZipFile(io.BytesIO(batch.content)) as archive:
            assert archive.testzip() is None
            report = json.loads(archive.read("batch-report.json"))
            assert report["failed"] == 0 and report["completed"] == 2
            assert report["items"][0]["warnings"] == [WARN, notice]
            assert report["items"][1]["warnings"] == [WARN]
            for i, identifier in enumerate((ID, OTHER), 1):
                prefix = f"{i:02d}_{identifier[:8]}/"
                assert "Καλημέρα 🌍" in archive.read(prefix + "transcript.txt").decode()
                assert (prefix + "translation_en.txt" in archive.namelist()) == (i == 2 or column != "translations")
                assert (prefix + "summary.json" in archive.namelist()) == (i == 2 or column != "summary")
        backup = client.get("/api/library/backup")
        assert backup.status_code == 409 and "No records were changed" in backup.json()["detail"]
    assert snapshot() == before


@pytest.mark.parametrize("encoding", ["UTF-8", "UTF-16le", "UTF-16be", "utf16-blob"])
def test_healthy_optional_unicode_is_unchanged(tmp_path, monkeypatch, encoding):
    seed(tmp_path, monkeypatch, "UTF-8" if encoding == "utf16-blob" else encoding)
    if encoding == "utf16-blob":
        with library._transaction() as conn:
            conn.execute("UPDATE transcripts SET translations=?,summary=? WHERE id=?", (
                sqlite3.Binary(json.dumps(TRANSLATIONS, ensure_ascii=False).encode("utf-16")),
                sqlite3.Binary(json.dumps(SUMMARY, ensure_ascii=False).encode("utf-16")), ID))
    before = snapshot()
    record = library.get(ID)
    assert record["translations"] == TRANSLATIONS and record["summary"] == SUMMARY
    assert record["processing_metadata"]["warnings"] == [WARN]
    assert snapshot() == before


@pytest.mark.parametrize("column,damage", [
    ("translations", r'{"en": [{"start": 0, "end": 2, "text": "\ud800"}]}'),
    ("summary", r'{"summary": "Greeting", "key_points": [], "chapters": [], "extra": NaN}'),
])
def test_invalid_values_do_not_break_detail_or_zip(tmp_path, monkeypatch, column, damage):
    seed(tmp_path, monkeypatch)
    with library._transaction() as conn:
        conn.execute(f"UPDATE transcripts SET {column}=? WHERE id=?", (damage, ID))
    before = snapshot()
    with TestClient(app.app, raise_server_exceptions=False) as client:
        detail = client.get(f"/api/library/{ID}")
        assert detail.status_code == 200
        assert detail.json()["segments"] == SEGMENTS
        assert NOTICES[column] in detail.json()["processing_metadata"]["warnings"]
        archive = client.get(f"/api/library/{ID}/download/zip")
        assert archive.status_code == 200
        with zipfile.ZipFile(io.BytesIO(archive.content)) as bundle:
            assert bundle.testzip() is None
            assert "Καλημέρα 🌍" in bundle.read("transcript.txt").decode()
    assert snapshot() == before


def test_absent_summary_and_escaped_unicode_remain_valid(tmp_path, monkeypatch):
    seed(tmp_path, monkeypatch)
    with library._transaction() as conn:
        conn.execute("UPDATE transcripts SET translations=?,summary=NULL WHERE id=?",
                     (json.dumps(TRANSLATIONS, ensure_ascii=True), ID))
    before = snapshot()
    with TestClient(app.app) as client:
        record = client.get(f"/api/library/{ID}").json()
        assert record["translations"] == TRANSLATIONS and record["summary"] is None
        assert record["processing_metadata"]["warnings"] == [WARN]
        assert client.get("/api/library/backup").status_code == 200
    assert snapshot() == before
