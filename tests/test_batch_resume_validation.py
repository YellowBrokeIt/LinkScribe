"""Restart must not submit malformed journal work or touch unrelated paths."""
import json

import pytest

import app
import batch_store
import library


BAD, GOOD = "a" * 32, "b" * 32
OPTIONS = dict(mode="audio", language="el", model="small", speakers=False,
               target="none", summary=False, highlights=False)


@pytest.mark.parametrize("damage", ["speaker_string", "speaker_int", "summary_string",
    "summary_null", "highlight_int", "empty", "oversized", "duplicate", "alias_duplicate",
    "job_path", "batch_path", "duplicate_options", "blob_options"])
def test_restart_rejects_malformed_journal_without_touching_other_work(monkeypatch, tmp_path, damage):
    monkeypatch.setattr(app, "DATA_DIR", tmp_path / "jobs")
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    monkeypatch.setattr(app, "jobs", {})
    monkeypatch.setattr(app, "batches", {})
    outside = tmp_path / "unrelated"
    outside.mkdir()
    marker = outside / "input.wav"
    marker.write_bytes(b"not owned by the batch")
    bad_id = "../../unrelated" if damage == "batch_path" else BAD
    bad_items = [dict(id="1" * 32, source="https://vimeo.com/12345671", title="Ελληνικά")]
    opts = dict(OPTIONS)
    if damage == "speaker_string": opts["speakers"] = "false"
    if damage == "speaker_int": opts["speakers"] = 1
    if damage == "summary_string": opts["summary"] = "false"
    if damage == "summary_null": opts["summary"] = None
    if damage == "highlight_int": opts["highlights"] = 0
    if damage == "empty": bad_items = []
    if damage == "oversized":
        bad_items = [dict(id=f"{i+100:032x}", source=f"https://vimeo.com/{i+12345671}",
                          title="Ελληνικά") for i in range(app.MAX_BATCH_SIZE + 1)]
    if damage in {"duplicate", "alias_duplicate"}:
        bad_items.append(dict(id="2" * 32, source=("https://player.vimeo.com/video/12345671"
            if damage == "alias_duplicate" else bad_items[0]["source"]), title="Duplicate"))
    if damage == "job_path": bad_items[0]["id"] = "../unrelated"
    batch_store.create(bad_id, bad_items, opts)
    if damage in {"duplicate_options", "blob_options"}:
        raw = json.dumps(opts)
        raw = '{"mode":"captions",' + raw[1:] if damage == "duplicate_options" else raw.encode("utf-8")
        with library._transaction() as conn:
            conn.execute("UPDATE batch_queue SET options=? WHERE id=?", (raw, bad_id))
    good = dict(OPTIONS)
    # An older journal legitimately lacks this newly added optional setting.
    del good["highlights"]
    good["speakers"] = True
    good["summary"] = True
    batch_store.create(GOOD, [dict(id="3" * 32, source="https://vimeo.com/12345672",
                                  title="Healthy")], good)
    original = batch_store.get(bad_id)
    submitted = []
    monkeypatch.setattr(app.pool, "submit", lambda fn, *args: submitted.append(args))

    app._restore_pending_batches()

    assert marker.read_bytes() == b"not owned by the batch"
    assert [args[0] for args in submitted] == [GOOD]
    assert submitted[0][5:] == (True, "none", True, False)
    assert set(app.batches) == {GOOD}
    assert set(app.jobs) == {"3" * 32}
    after = batch_store.get(bad_id)
    assert after["status"] == "error"
    assert after["options"] == original["options"]
    assert after["jobs"] == original["jobs"]
    assert batch_store.get(GOOD)["status"] == "queued"
