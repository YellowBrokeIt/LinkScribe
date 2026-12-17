"""Saved highlights must not invalidate an editor's own later corrections."""
from copy import deepcopy

import pytest
from fastapi.testclient import TestClient

import app
import library
from test_bilingual_saved_exports import browser_page, _open_record

ID = "a" * 32
SOURCE = [{"start": 0.0, "end": 2.0, "text": "The original recording is here.", "speaker": "Speaker 1"},
          {"start": 2.0, "end": 5.0, "text": "Keep the source document.", "speaker": "Speaker 2"}]


@pytest.fixture
def record(tmp_path, monkeypatch):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "saved.sqlite3")
    monkeypatch.setattr(app, "DATA_DIR", tmp_path / "jobs")
    monkeypatch.setattr(app, "jobs", {})
    monkeypatch.setattr(app, "batches", {})
    library.save(ID, "uploaded:owned.wav", "Owned highlight text", "en", "saved", deepcopy(SOURCE))
    return library.get(ID)


def test_expected_revision_rejects_stale_request(record, monkeypatch):
    client = TestClient(app.app)
    library.update(ID, "Renamed externally", SOURCE)
    before = library.get(ID)
    def forbidden(*args, **kwargs):
        pytest.fail("A stale request must not select highlights")
    monkeypatch.setattr(app, "select_highlights", forbidden)
    response = client.post(f"/api/library/{ID}/highlights", params={"expected_updated_at": record["updated_at"]})
    assert response.status_code == 409, response.text
    assert library.get(ID) == before


@pytest.mark.parametrize("explicit", [True, False])
def test_expected_revision_rechecked_at_write(record, monkeypatch, explicit):
    client = TestClient(app.app)
    original = app.select_highlights
    def select(*args, **kwargs):
        value = original(*args, **kwargs)
        library.update(ID, "Renamed during selection", SOURCE)
        return value
    monkeypatch.setattr(app, "select_highlights", select)
    response = client.post(f"/api/library/{ID}/highlights", params={"expected_updated_at": record["updated_at"]} if explicit else {})
    assert response.status_code == 409, response.text
    assert library.get(ID)["title"] == "Renamed during selection"
    assert library.get(ID)["highlights"] is None


@pytest.mark.parametrize("reopen", [False, True])
def test_browser_highlights_reconcile_own_revision(record, browser_page, reopen):
    client, page, pw = browser_page
    _open_record(page, pw, "Owned highlight text")
    page.evaluate("""() => {
      const original=window.fetch;
      window.fetch=async (path,options) => {
        if(path.includes('/highlights') && options?.method==='POST')
          await new Promise(resolve=>window.releaseHighlights=resolve);
        return original(path,options);
      };
    }""")
    page.locator("#editor-highlights").click()
    page.wait_for_function("typeof window.releaseHighlights === 'function'")
    if reopen:
        page.locator("#editor-close").click()
        _open_record(page, pw, "Owned highlight text")
    field = page.locator("#editor-rows textarea").first
    field.fill("Correction while highlights were pending.")
    pw.expect(page.locator("#editor-save")).to_be_disabled()
    page.evaluate("window.releaseHighlights()")
    # Wait for the real commit, then the application's completion handler.
    pw.expect(page.locator("#editor-message")).to_contain_text("unsaved edits")
    pw.expect(field).to_have_value("Correction while highlights were pending.")
    assert library.get(ID)["highlights"] is not None
    pw.expect(page.locator("#editor-save")).to_be_enabled()
    page.locator("#editor-save").click()
    pw.expect(page.locator("#editor-message")).to_contain_text("Saved.")
    assert library.get(ID)["segments"][0]["text"] == "Correction while highlights were pending."
    assert library.get(ID)["highlights"] is None


@pytest.mark.parametrize("explicit", [True, False])
def test_exact_receipt_refuses_later_revision(record, monkeypatch, explicit):
    client = TestClient(app.app)
    original = library.set_highlights_revision
    def set_then_edit(*args, **kwargs):
        revision = original(*args, **kwargs)
        library.update(ID, "Renamed after selection", SOURCE)
        return revision
    monkeypatch.setattr(library, "set_highlights_revision", set_then_edit)
    response = client.post(f"/api/library/{ID}/highlights", params={"expected_updated_at": record["updated_at"]} if explicit else {})
    assert response.status_code == 409, response.text
    saved = library.get(ID)
    assert saved["title"] == "Renamed after selection"
    assert saved["highlights"] is not None  # Title-only edits preserve output.


def test_browser_highlights_do_not_rebase_newer_saved_source(record, browser_page):
    client, page, pw = browser_page
    _open_record(page, pw, "Owned highlight text")
    page.evaluate("""() => {
      const original=window.fetch;
      window.fetch=async (path,options) => {
        const response=await original(path,options);
        if(path.includes('/highlights') && options?.method==='POST')
          await new Promise(resolve=>window.releaseHighlights=resolve);
        return response;
      };
    }""")
    page.locator("#editor-highlights").click()
    page.wait_for_function("typeof window.releaseHighlights === 'function'")
    assert library.get(ID)["highlights"] is not None
    changed = deepcopy(SOURCE)
    changed[0]["text"] = "Different external source."
    library.update(ID, "Owned highlight text", changed)
    page.locator("#editor-close").click()
    _open_record(page, pw, "Owned highlight text")
    field = page.locator("#editor-rows textarea").first
    pw.expect(field).to_have_value("Different external source.")
    field.fill("Correction to the newer source.")
    pw.expect(page.locator("#editor-save")).to_be_disabled()
    page.evaluate("window.releaseHighlights()")
    pw.expect(page.locator("#editor-save")).to_be_enabled()
    pw.expect(field).to_have_value("Correction to the newer source.")
    pw.expect(page.locator("#editor-highlights-result")).to_be_hidden()
    page.locator("#editor-save").click()
    pw.expect(page.locator("#editor-message")).to_contain_text("Saved.")
    assert library.get(ID)["segments"][0]["text"] == "Correction to the newer source."
    assert library.get(ID)["highlights"] is None


def test_legacy_request_still_works_without_concurrent_edit(record):
    response = TestClient(app.app).post(f"/api/library/{ID}/highlights")
    assert response.status_code == 200, response.text
    assert response.json() == library.get(ID)
    assert response.json()["updated_at"] > record["updated_at"]
    assert response.json()["highlights"] is not None
