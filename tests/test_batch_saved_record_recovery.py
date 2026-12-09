"""A damaged saved item must not abandon the remaining interrupted batch."""
import sqlite3
import sys
from sources import parse_source

import pytest
from fastapi.testclient import TestClient

import app
import batch_store
import library

BID = "a" * 32
IDS = [str(n) * 32 for n in range(1, 4)]
SEGMENTS = [{"start": 0.0, "end": 1.0, "text": "Καλημέρα"}]


@pytest.fixture
def recovery(monkeypatch, tmp_path):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    monkeypatch.setattr(app, "jobs", {})
    monkeypatch.setattr(app, "batches", {})
    items = [dict(id=identifier, source=f"https://vimeo.com/{12345671+i}",
                  title=f"Item {i}") for i, identifier in enumerate(IDS)]
    batch_store.create(BID, items, dict(mode="audio", language="el", model="tiny",
                                       speakers=False, target="none", summary=False))
    batch_store.mark_batch(BID, "working")
    app.batches[BID] = app.Batch(id=BID, workdir=tmp_path, job_ids=IDS)
    for item in items:
        directory = tmp_path / item["id"]
        directory.mkdir()
        (directory / "audio.webm.part").write_bytes(b"old input")
        app.jobs[item["id"]] = app.Job(id=item["id"], workdir=directory,
                                      source=item["source"], title=item["title"], batch_id=BID)
    sources = [parse_source(item["source"]) for item in items]
    processed = []

    def save(identifier, source):
        library.save(identifier, source, "Saved", "el", "local_audio_ai", SEGMENTS)

    def process(identifier, source, *args):
        processed.append(identifier)
        save(identifier, source.url)
        app._complete_job(identifier, library.get(identifier))

    monkeypatch.setattr(app, "_process_link", process)

    def run():
        app._process_batch(BID, sources, "audio", "el", "tiny", False, "none", False)

    # Second item was saved before acknowledgement; must never be fetched again.
    save(IDS[1], items[1]["source"])
    batch_store.mark_item(IDS[1], "working")
    return run, processed, save, items


def raw_record(identifier):
    # BLOB casts allow a byte-for-byte comparison even for malformed TEXT.
    with library._transaction() as conn:
        return tuple(conn.execute("""SELECT id,source,title,language,method,
            CAST(segments AS BLOB),plain_text,CAST(translations AS BLOB),
            CAST(summary AS BLOB),CAST(processing_metadata AS BLOB),
            CAST(highlights AS BLOB),created_at,updated_at
            FROM transcripts WHERE id=?""", (identifier,)).fetchone())


@pytest.mark.parametrize("state", ["working", "done"])
@pytest.mark.parametrize("damage", ["segments", "translations", "summary", "deep", "invalid_text", "shape", "translation_shape", "summary_shape",
    "duplicate_text", "surrogate", "nan", "missing_time", "backwards", "empty_source"])
def test_damaged_saved_item_does_not_stop_recovery(recovery, state, damage):
    run, processed, save, items = recovery
    save(IDS[0], items[0]["source"])
    batch_store.mark_item(IDS[0], state, library_id=IDS[0])
    with library._transaction() as conn:
        if damage == "invalid_text":
            conn.execute("UPDATE transcripts SET segments=CAST(X'FF' AS TEXT) WHERE id=?", (IDS[0],))
        elif damage == "deep":
            conn.execute("UPDATE transcripts SET segments=? WHERE id=?", ("[" * (sys.getrecursionlimit() + 100) + "]" * (sys.getrecursionlimit() + 100), IDS[0]))
        elif damage == "shape":
            conn.execute("UPDATE transcripts SET segments='[[]]' WHERE id=?", (IDS[0],))
        elif damage == "translation_shape":
            conn.execute("UPDATE transcripts SET translations='[]' WHERE id=?", (IDS[0],))
        elif damage == "summary_shape":
            conn.execute("UPDATE transcripts SET summary='[1]' WHERE id=?", (IDS[0],))
        elif damage in {"duplicate_text", "surrogate", "nan", "missing_time", "backwards", "empty_source"}:
            raw = {
                "duplicate_text": '[{"start":0,"end":1,"text":"Original","text":"Changed"}]',
                "surrogate": r'[{"start":0,"end":1,"text":"\ud800"}]',
                "nan": '[{"start":0,"end":1,"text":"Original","extra":NaN}]',
                "missing_time": '[{"text":"Original"}]',
                "backwards": '[{"start":2,"end":3,"text":"First"},{"start":0,"end":1,"text":"Second"}]',
                "empty_source": '[]',
            }[damage]
            conn.execute("UPDATE transcripts SET segments=? WHERE id=?", (raw, IDS[0]))
        else:
            conn.execute(f"UPDATE transcripts SET {damage}='{{' WHERE id=?", (IDS[0],))
    before = raw_record(IDS[0])
    intact = raw_record(IDS[1])
    run()
    stored = batch_store.get(BID)
    assert stored["status"] == "done"
    optional_decode_damage = damage in {"translations", "summary", "translation_shape", "summary_shape"}
    assert [j["status"] for j in stored["jobs"]] == ["done" if optional_decode_damage else "error", "done", "done"]
    if optional_decode_damage:
        assert stored["jobs"][0]["library_id"] == IDS[0]
        assert not stored["jobs"][0]["error"]
        assert any(f"Saved {damage.replace('translation_shape', 'translations').replace('summary_shape', 'summary')} could not be decoded" in warning
                   for warning in app.jobs[IDS[0]].warnings)
        assert library.get(IDS[0])["segments"] == SEGMENTS
    else:
        assert "library record was not changed" in stored["jobs"][0]["error"]
    assert processed == [IDS[2]]
    assert raw_record(IDS[0]) == before and raw_record(IDS[1]) == intact
    assert library.get(IDS[2])["segments"] == SEGMENTS
    assert app.batches[BID].completed == 3 and app.batches[BID].failed == (0 if optional_decode_damage else 1)
    assert all(j.finished_at > 0 for j in app.jobs.values())
    assert all(not list(j.workdir.glob("audio.*")) for j in app.jobs.values())


def test_terminal_error_is_not_resurrected_by_saved_record(recovery):
    run, processed, save, items = recovery
    save(IDS[0], items[0]["source"])
    batch_store.mark_item(IDS[0], "error", error="Previous attempt failed")
    before = raw_record(IDS[0])
    run()
    first = batch_store.get(BID)["jobs"][0]
    assert first["status"] == "error" and first["error"] == "Previous attempt failed"
    assert not first["library_id"] and processed == [IDS[2]]
    assert raw_record(IDS[0]) == before


def test_healthy_saved_record_and_later_work(recovery):
    run, processed, save, items = recovery
    save(IDS[0], items[0]["source"])
    batch_store.mark_item(IDS[0], "done", library_id=IDS[0])
    before = [raw_record(i) for i in IDS[:2]]
    run()
    assert processed == [IDS[2]]
    assert [raw_record(i) for i in IDS[:2]] == before
    assert [j["status"] for j in batch_store.get(BID)["jobs"]] == ["done"] * 3


def test_unexpected_database_error_still_aborts(recovery, monkeypatch):
    run, processed, _, _ = recovery

    def unavailable(identifier):
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(library, "get", unavailable)
    with pytest.raises(sqlite3.OperationalError, match="database is locked"):
        run()
    assert not processed
    assert batch_store.get(BID)["jobs"][0]["status"] == "queued"


def test_ambiguous_source_is_explicit_in_library_api(recovery):
    _, _, save, items = recovery
    save(IDS[0], items[0]["source"])
    with library._transaction() as conn:
        conn.execute("UPDATE transcripts SET segments=? WHERE id=?", (
            '[{"start":0,"end":1,"text":"Original","text":"Changed"}]', IDS[0]))
    before = raw_record(IDS[0])
    client = TestClient(app.app)
    for suffix in ("", "/download/txt", "/download/zip"):
        response = client.get(f"/api/library/{IDS[0]}{suffix}")
        assert response.status_code == 409
        assert "library record was not changed" in response.json()["detail"]
    assert client.get(f"/api/library/{IDS[1]}").json()["segments"] == SEGMENTS
    assert raw_record(IDS[0]) == before

def test_changed_pending_settings_never_start_media(recovery):
    run, processed, _, _ = recovery
    intact = raw_record(IDS[1])
    with library._transaction() as conn:
        conn.execute("UPDATE batch_queue SET options=? WHERE id=?", (
            '{"mode":"audio","language":"en","model":"tiny","speakers":false,"target":"none","summary":false}', BID))
    with pytest.raises(ValueError, match="Saved batch settings changed"):
        run()
    assert not processed
    assert raw_record(IDS[1]) == intact
    assert library.get(IDS[0]) is None and library.get(IDS[2]) is None
    assert batch_store.get(BID)["jobs"][0]["status"] == "queued"
