"""One damaged durable record must not prevent the healthy batch ZIP exports."""
import io
import json
import sqlite3
import zipfile

import pytest

import app
import batch_store
import library

BID = "a" * 32
IDS = ["1" * 32, "2" * 32]
SEG = {"start": 0.0, "end": 1.0, "text": "Καλημέρα", "speaker": "Speaker 1"}


@pytest.fixture
def completed(monkeypatch, tmp_path):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    items = [dict(id=i, source=f"https://vimeo.com/{12345671+n}", title="Ελληνικά")
             for n, i in enumerate(IDS)]
    batch_store.create(BID, items, {})
    for item in items:
        library.save(item["id"], item["source"], item["title"], "el", "local_audio_ai", [SEG],
                     translations={"en": [{**SEG, "text": "Good morning"}]},
                     summary={"summary": "Greeting.", "key_points": ["Greeting"],
                              "chapters": [{"start": 0.0, "title": "Greeting"}]})
        batch_store.mark_item(item["id"], "done", library_id=item["id"])
    batch_store.mark_batch(BID, "done")


def contents():
    with zipfile.ZipFile(io.BytesIO(app._batch_archive(BID))) as archive:
        assert archive.testzip() is None
        return {name: archive.read(name) for name in archive.namelist()}


def raw_rows():
    with library._transaction() as conn:
        return [tuple(row) for row in conn.execute("""SELECT id,source,title,language,method,
            CAST(segments AS BLOB),CAST(translations AS BLOB),CAST(summary AS BLOB),
            CAST(processing_metadata AS BLOB),CAST(highlights AS BLOB),plain_text,created_at,updated_at
            FROM transcripts ORDER BY id""")]


@pytest.mark.parametrize("column,damage", [
    ("segments", None), ("translations", None), ("summary", None),
    ("segments", "[[]]"), ("segments", '[{"text":"missing times"}]'),
    ("translations", "[]"), ("translations", '{"en":null}'),
    ("summary", "[1]"), ("summary", '{"summary":"missing chapters"}'),
    ("segments", '[{"start":0,"end":1,"text":"\\ud800"}]'),
])
@pytest.mark.parametrize("terminal", ["done", "error"])
def test_archive_isolates_decode_and_render_damage(completed, column, damage, terminal):
    if terminal == "error":
        # A saved-before-acknowledgement item in a failed batch is eligible too.
        with library._transaction() as conn:
            conn.execute("UPDATE batch_queue_items SET status='working',library_id='' WHERE job_id=?", (IDS[0],))
        batch_store.mark_batch(BID, "error")
    baseline = contents()
    with library._transaction() as conn:
        if damage is None:
            conn.execute(f"UPDATE transcripts SET {column}=CAST(X'FF' AS TEXT) WHERE id=?", (IDS[0],))
        else:
            conn.execute(f"UPDATE transcripts SET {column}=? WHERE id=?", (damage, IDS[0]))
    before, journal = raw_rows(), batch_store.get(BID)
    actual = contents()
    report = json.loads(actual["batch-report.json"])
    assert (report["completed"], report["failed"]) == (2, 1)
    failed = report["items"][0]
    assert failed["status"] == "error" and failed["library_id"] == IDS[0]
    assert "could not be read" in failed["error"] and "not changed" in failed["error"]
    assert not any(name.startswith("01_") for name in actual)
    healthy = {name: data for name, data in baseline.items() if name.startswith("02_")}
    assert len(healthy) == 10
    assert {name: data for name, data in actual.items() if name.startswith("02_")} == healthy
    assert report["items"][1] == json.loads(baseline["batch-report.json"])["items"][1]
    assert raw_rows() == before and batch_store.get(BID) == journal


@pytest.mark.parametrize("error", [OSError("disk failure"), sqlite3.OperationalError("database is locked")])
def test_unexpected_export_error_propagates(completed, monkeypatch, error):
    def fail(*args, **kwargs):
        raise error
    monkeypatch.setattr(app, "_exports", fail)
    with pytest.raises(type(error), match=str(error)):
        contents()
