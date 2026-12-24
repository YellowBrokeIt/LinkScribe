"""Saved text can regain missing AI results without reacquiring its media."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import io
import json
import os
import threading
import zipfile

import pytest
from fastapi.testclient import TestClient

import app
import library
import library_backup
from source_highlights import select_highlights
from test_bilingual_saved_exports import browser_page, _open_record

ID = "a" * 32
SOURCE = [{"start": 0.0, "end": 2.0, "text": "The red folder is here.", "speaker": "Speaker 1"},
          {"start": 2.0, "end": 5.0, "text": "Keep the original recording.", "speaker": "Speaker 2"}]
GREEK = [{**SOURCE[0], "text": "Ο κόκκινος φάκελος είναι εδώ."},
         {**SOURCE[1], "text": "Κρατήστε την αρχική ηχογράφηση."}]
SUMMARY = {"summary": "The speakers discuss a folder and the original recording.",
           "key_points": ["Keep the recording."], "chapters": [{"start": 2.0, "title": "Recording"}]}


@pytest.fixture
def saved(tmp_path, monkeypatch):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "saved.sqlite3")
    monkeypatch.setattr(app, "DATA_DIR", tmp_path / "jobs")
    monkeypatch.setattr(app, "jobs", {})
    monkeypatch.setattr(app, "batches", {})
    monkeypatch.setattr(app, "_saved_generation_slot", threading.BoundedSemaphore(1))
    calls = []
    def translate(segments, target, source_language=None):
        calls.append(("translation", deepcopy(segments), target, source_language))
        return deepcopy(GREEK)
    def summarize(segments, source_language=None):
        calls.append(("summary", deepcopy(segments), source_language))
        return deepcopy(SUMMARY)
    monkeypatch.setattr(app, "translate_segments", translate)
    monkeypatch.setattr(app, "summarize_segments", summarize)
    monkeypatch.setattr(app, "_release_audio_models", lambda: None)
    def forbidden(*args, **kwargs):
        pytest.fail("Saved generation must not reacquire or recognize audio")
    monkeypatch.setattr(app, "_recognize", forbidden)
    monkeypatch.setattr(app, "_captions", forbidden)
    library.save(ID, "uploaded:owned.wav", "Owned saved text", "en", "saved", deepcopy(SOURCE),
                 processing_metadata={"warnings": ["Earlier optional output was unavailable."], "user_edited": True},
                 highlights=select_highlights(SOURCE, source_language="en"))
    with ThreadPoolExecutor(max_workers=1) as pool:
        monkeypatch.setattr(app, "pool", pool)
        yield calls


def generate(client, kind, expected=None, identifier=ID, **kwargs):
    if expected is None:
        expected = library.get(identifier)["updated_at"]
    return client.post(f"/api/library/{identifier}/generate/{kind}",
                       params={"expected_updated_at": expected}, **kwargs)


def test_generate_both_targets_summary_export_search_restore(saved, tmp_path, monkeypatch):
    client = TestClient(app.app)
    initial = library.get(ID)
    first = generate(client, "el")
    assert first.status_code == 200, first.text
    assert first.json()["translations"] == {"el": GREEK}
    assert generate(client, "en").status_code == 200
    result = generate(client, "summary")
    assert result.status_code == 200, result.text
    record = result.json()
    assert record == library.get(ID)
    assert record["translations"] == {"el": GREEK, "en": SOURCE}
    assert record["summary"] == SUMMARY
    for field in ("segments", "source", "created_at", "title", "method", "highlights", "processing_metadata"):
        assert record[field] == initial[field]
    assert record["updated_at"] > initial["updated_at"]
    assert saved == [("translation", SOURCE, "el", "en"), ("summary", SOURCE, "en")]
    assert generate(client, "el").status_code == 409
    assert generate(client, "summary").status_code == 409
    assert len(saved) == 2
    prefix = f"/api/library/{ID}"
    assert "κόκκινος" in client.get(prefix + "/download/translation_el_txt").text
    assert client.get(prefix + "/download/summary_json").json() == SUMMARY
    with zipfile.ZipFile(io.BytesIO(client.get(prefix + "/download/zip").content)) as z:
        assert {"translation_en.srt", "translation_el.vtt", "summary.json", "highlights.json"} <= set(z.namelist())
    assert library.list_items("κοκκινος")[0]["id"] == ID
    backup, count = library_backup.make_backup()
    assert count == 1
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "restored.sqlite3")
    assert library_backup.restore_backup(backup)["imported"] == 1
    assert library.get(ID) == record
    assert library.list_items("κοκκινος")[0]["id"] == ID


def test_edit_then_regenerate_and_original_language_copy(saved, monkeypatch):
    client = TestClient(app.app)
    assert generate(client, "el").status_code == 200
    record = library.get(ID)
    changes = deepcopy(SOURCE)
    changes[0]["text"] = "Corrected original source."
    edit = client.put(f"/api/library/{ID}", json={"title": record["title"], "segments": changes,
                                                    "expected_updated_at": record["updated_at"]})
    assert edit.status_code == 200
    assert library.get(ID)["translations"] == {}
    assert generate(client, "el", record["updated_at"]).status_code == 409
    assert len(saved) == 1
    # A same-language output copies the edited source without model use.
    output = generate(client, "en")
    assert output.status_code == 200
    assert output.json()["translations"] == {"en": changes}
    assert len(saved) == 1
    translated = [{**changes[0], "text": "Διορθωμένο αρχικό κείμενο."}, GREEK[1]]
    def model(segments, target, source_language):
        assert segments == changes and target == "el" and source_language == "en"
        return translated
    monkeypatch.setattr(app, "translate_segments", model)
    assert generate(client, "el").json()["translations"]["el"] == translated


@pytest.mark.parametrize("mode,status", [("model", 422), ("bad-timing", 422), ("edit", 409), ("delete", 404)])
def test_failure_or_concurrent_source_change_does_not_store_output(saved, monkeypatch, mode, status):
    before = library.get(ID)
    def model(segments, target, source_language):
        if mode == "model":
            raise app.EnhancementError("Local model rejected output.")
        if mode == "bad-timing":
            return [{**GREEK[0], "start": 1}, GREEK[1]]
        if mode == "edit":
            library.update(ID, "Edited concurrently", [{**SOURCE[0], "text": "New source."}, SOURCE[1]])
        if mode == "delete":
            library.delete(ID)
        return deepcopy(GREEK)
    monkeypatch.setattr(app, "translate_segments", model)
    response = generate(TestClient(app.app), "el")
    assert response.status_code == status, response.text
    after = library.get(ID)
    if mode == "delete":
        assert after is None
    elif mode == "edit":
        assert after["segments"][0]["text"] == "New source."
        assert after["translations"] == {}
    else:
        assert after == before
    assert app._saved_generation_slot.acquire(blocking=False)
    app._saved_generation_slot.release()


def test_raw_damaged_target_and_cross_origin_rejected_without_model(saved):
    client = TestClient(app.app)
    assert generate(client, "el", headers={"origin": "https://unrelated.example"}).status_code == 403
    assert generate(client, "fr").status_code == 400
    assert generate(client, "el", identifier="b" * 32, expected=1).status_code == 404
    with library._transaction() as db:
        raw = '{"en": [], "el": []}'
        db.execute("UPDATE transcripts SET translations=? WHERE id=?", (raw, ID))
    assert generate(client, "el").status_code == 409
    assert saved == []
    with library._transaction() as db:
        assert db.execute("SELECT translations FROM transcripts WHERE id=?", (ID,)).fetchone()[0] == raw
    # Separate summary column can still be filled; damaged translations stay intact.
    assert generate(client, "summary").status_code == 200
    with library._transaction() as db:
        assert db.execute("SELECT translations FROM transcripts WHERE id=?", (ID,)).fetchone()[0] == raw


def test_worker_serialization_queue_bound_and_stale_queued_source(saved):
    client = TestClient(app.app)
    entered = threading.Event()
    release = threading.Event()
    def occupied():
        entered.set()
        assert release.wait(5)
    blocker = app.pool.submit(occupied)
    assert entered.wait(5)
    with ThreadPoolExecutor(max_workers=1) as requester:
        first = requester.submit(generate, client, "el")
        try:
            # Detect the real queued task, not a sleep-based guess.
            import time
            deadline = time.monotonic() + 5
            while app.pool._work_queue.qsize() == 0 and time.monotonic() < deadline:
                time.sleep(0.01)
            assert app.pool._work_queue.qsize() == 1
            assert generate(client, "summary").status_code == 429
            library.update(ID, "Renamed while queued", SOURCE)
        finally:
            release.set()
        assert blocker.result(timeout=5) is None
        assert first.result(timeout=5).status_code == 409
    assert saved == []
    assert generate(client, "summary").status_code == 200


def test_actual_retained_native_outputs_can_be_saved_without_reinference(saved, monkeypatch, tmp_path):
    translation_path = os.environ.get("LINKSCRIBE_GENERATION_TRANSLATION_ARTIFACT")
    summary_path = os.environ.get("LINKSCRIBE_GENERATION_SUMMARY_ARTIFACT")
    if not translation_path or not summary_path:
        pytest.skip("Optional retained actual native artifacts required")
    with zipfile.ZipFile(translation_path) as z:
        translations = json.loads(z.read("translation-evaluation.json"))["cases"]
    with zipfile.ZipFile(summary_path) as z:
        summaries = json.loads(z.read("summary-evaluation.json"))["cases"]
    client = TestClient(app.app)
    for i, case in enumerate(translations):
        identifier = f"{i+1:032x}"
        source = case["segments"]
        library.save(identifier, "owned", case["id"], case["source_language"], "saved", source)
        def replay(segments, target, source_language):
            assert segments == source and target == case["target_language"]
            if not case.get("translation"):
                raise app.EnhancementError(case["error"]["message"])
            return case["translation"]
        monkeypatch.setattr(app, "translate_segments", replay)
        response = generate(client, case["target_language"], identifier=identifier)
        if case.get("translation"):
            assert response.status_code == 200, response.text
            assert library.get(identifier)["translations"] == {case["target_language"]: case["translation"]}
        else:
            assert response.status_code == 422 and library.get(identifier)["translations"] == {}
        assert library.get(identifier)["segments"] == source
    for i, case in enumerate(summaries):
        record = case["record"]
        identifier = f"{i+100:032x}"
        library.save(identifier, "owned", case["id"], record["language"], "saved", record["segments"])
        monkeypatch.setattr(app, "summarize_segments", lambda segments, source_language: record["summary"])
        response = generate(client, "summary", identifier=identifier)
        assert response.status_code == 200, response.text
        assert library.get(identifier)["summary"] == record["summary"]
    backup, count = library_backup.make_backup()
    assert count == 1 + len(translations) + len(summaries)
    before = {item["id"]: library.get(item["id"]) for item in library.list_items(limit=50)}
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "actual-restored.sqlite3")
    assert library_backup.restore_backup(backup)["imported"] == count
    assert all(library.get(identifier) == record for identifier, record in before.items())


def test_browser_saved_generation_and_edit_invalidation(saved, browser_page):
    client, page, pw = browser_page
    _open_record(page, pw, "Owned saved text")
    page.set_viewport_size({"width": 390, "height": 844})
    greek = page.locator("#editor-generate-el")
    summary = page.locator("#editor-generate-summary")
    greek.click()
    pw.expect(greek).to_have_text("Greek saved")
    pw.expect(greek).to_be_disabled()
    pw.expect(page.locator(".segment-translation p").first).to_have_text(GREEK[0]["text"])
    summary.click()
    pw.expect(summary).to_have_text("Summary saved")
    pw.expect(page.locator("#editor-summary-result")).to_contain_text(SUMMARY["summary"])
    page.locator("#editor-rows textarea").first.fill("Corrected source.")
    pw.expect(page.locator("#editor-generate-en")).to_be_disabled()
    page.locator("#editor-save").click()
    pw.expect(greek).to_have_text("Create Greek output")
    pw.expect(greek).to_be_enabled()
    pw.expect(summary).to_be_enabled()
    pw.expect(page.locator(".segment-translation")).to_have_count(0)
    pw.expect(page.locator("#editor-summary-result")).to_be_hidden()
    assert library.get(ID)["segments"][0]["text"] == "Corrected source."
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")



def test_browser_preserves_unsaved_edit_while_generation_response_pending(saved, browser_page):
    client, page, pw = browser_page
    _open_record(page, pw, "Owned saved text")
    page.evaluate("""() => {
      const original=window.fetch;
      window.fetch=async (path,options) => {
        const response=await original(path,options);
        if(path.includes('/generate/')) await new Promise(resolve=>window.releaseGeneration=resolve);
        return response;
      };
    }""")
    page.locator("#editor-generate-el").click()
    page.wait_for_function("typeof window.releaseGeneration === 'function'")
    text = page.locator("#editor-rows textarea").first
    text.fill("Newer unsaved correction.")
    pw.expect(page.locator("#editor-save")).to_be_disabled()
    page.evaluate("window.releaseGeneration()")
    pw.expect(text).to_have_value("Newer unsaved correction.")
    pw.expect(page.locator("#editor-message")).to_contain_text("newer unsaved edits")
    pw.expect(page.locator("#editor-save")).to_be_enabled()
    page.locator("#editor-save").click()
    pw.expect(page.locator("#editor-message")).to_contain_text("Older translations")
    assert library.get(ID)["segments"][0]["text"] == "Newer unsaved correction."
    assert library.get(ID)["translations"] == {}


def test_browser_reopened_record_keeps_edit_and_reconciles_pending_generation(saved, browser_page):
    client, page, pw = browser_page
    _open_record(page, pw, "Owned saved text")
    # Hold the outbound request, not the response, so reopening reads the
    # pre-generation revision from the real API and SQLite library.
    page.evaluate("""() => {
      const original=window.fetch;
      window.fetch=async (path,options) => {
        if(path.includes('/generate/')) await new Promise(resolve=>window.releaseGeneration=resolve);
        return original(path,options);
      };
    }""")
    page.locator("#editor-generate-el").click()
    page.wait_for_function("typeof window.releaseGeneration === 'function'")
    page.locator("#editor-close").click()
    _open_record(page, pw, "Owned saved text")
    text = page.locator("#editor-rows textarea").first
    text.fill("Correction after reopening.")
    pw.expect(page.locator("#editor-save")).to_be_disabled()
    page.evaluate("window.releaseGeneration()")
    pw.expect(page.locator("#editor-save")).to_be_enabled()
    pw.expect(text).to_have_value("Correction after reopening.")
    assert library.get(ID)["translations"] == {"el": GREEK}
    page.locator("#editor-save").click()
    pw.expect(page.locator("#editor-message")).to_contain_text("Older translations")
    assert library.get(ID)["segments"][0]["text"] == "Correction after reopening."
    assert library.get(ID)["translations"] == {}


def test_browser_reopened_newer_source_does_not_accept_old_generation_response(saved, browser_page):
    client, page, pw = browser_page
    _open_record(page, pw, "Owned saved text")
    page.evaluate("""() => {
      const original=window.fetch;
      window.fetch=async (path,options) => {
        const response=await original(path,options);
        if(path.includes('/generate/')) await new Promise(resolve=>window.releaseGeneration=resolve);
        return response;
      };
    }""")
    page.locator("#editor-generate-el").click()
    page.wait_for_function("typeof window.releaseGeneration === 'function'")
    assert library.get(ID)["translations"] == {"el": GREEK}
    # Another client saved a new source after generation committed.
    current = library.get(ID)
    changed = deepcopy(SOURCE)
    changed[0]["text"] = "Different saved source."
    response = client.put(f"/api/library/{ID}", json={"title": current["title"], "segments": changed,
                                                        "expected_updated_at": current["updated_at"]})
    assert response.status_code == 200
    page.locator("#editor-close").click()
    _open_record(page, pw, "Owned saved text")
    text = page.locator("#editor-rows textarea").first
    pw.expect(text).to_have_value("Different saved source.")
    text.fill("Correction to the newer source.")
    page.evaluate("window.releaseGeneration()")
    pw.expect(page.locator("#editor-save")).to_be_enabled()
    pw.expect(text).to_have_value("Correction to the newer source.")
    pw.expect(page.locator(".segment-translation")).to_have_count(0)
    page.locator("#editor-save").click()
    pw.expect(page.locator("#editor-message")).to_contain_text("Older translations")
    assert library.get(ID)["segments"][0]["text"] == "Correction to the newer source."
    assert library.get(ID)["translations"] == {}
