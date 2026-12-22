"""Prepare failed public links without silently reprocessing or reusing permission."""
from copy import deepcopy
import hashlib
import io
import json
import os
from pathlib import Path
import zipfile

import pytest
from fastapi.testclient import TestClient

import app
import batch_store
import library

BATCH = "a" * 32
IDS = [str(n) * 32 for n in range(1, 5)]
URLS = [f"https://vimeo.com/{12345670+n}" for n in range(1, 5)]
SOURCE = [{"start": 0., "end": 1., "text": "Owned source."}]
OPTIONS = dict(mode="audio", language="auto", model="small", speakers=False,
               target="none", summary=False, highlights=False)


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    monkeypatch.setattr(app, "DATA_DIR", tmp_path / "jobs")
    monkeypatch.setattr(app, "jobs", {})
    monkeypatch.setattr(app, "batches", {})
    calls = []
    monkeypatch.setattr(app.pool, "submit", lambda fn, *args: calls.append((fn, args)))
    yield TestClient(app.app), calls


def _seed():
    batch_store.create(BATCH, [dict(id=i, source=u, title=u) for i, u in zip(IDS, URLS)], OPTIONS)
    for i in (0, 2, 3):
        library.save(IDS[i], URLS[i], URLS[i], "en", "local_audio_ai", SOURCE)
    batch_store.mark_item(IDS[0], "done", library_id=IDS[0])
    batch_store.mark_item(IDS[1], "error", error="Provider returned no downloadable video formats.")
    batch_store.mark_item(IDS[2], "done", library_id=IDS[2])
    batch_store.delete_library_record(IDS[2])
    batch_store.mark_item(IDS[3], "error", error="Saved before worker failure")
    batch_store.mark_batch(BATCH, "done")


def _snapshot():
    with library._transaction() as db:
        db.text_factory = bytes
        return [[tuple(row) for row in db.execute(f"SELECT * FROM {table} ORDER BY 1")]
                for table in ("batch_queue", "batch_queue_items", "transcripts")]


def test_prepare_only_unsaved_failed_sources(isolated):
    client, calls = isolated
    _seed()
    before = _snapshot()
    detail = client.get(f"/api/batches/{BATCH}").json()
    assert detail["failed_sources"] == [URLS[1]]
    assert detail["failed"] == 3 and detail["completed"] == 4
    assert detail["jobs"][2]["error"] == batch_store.REMOVED_ERROR
    assert client.get(f"/api/batches/{BATCH}").json() == detail
    assert _snapshot() == before and not calls
    # Restart means neither in-memory batch nor job object is needed.
    app.jobs.clear(); app.batches.clear()
    assert client.get(f"/api/batches/{BATCH}").json() == detail


@pytest.mark.parametrize("damage", ["working", "error", "duplicate", "noncanonical", "unreadable", "empty_error"])
def test_prepare_fails_closed_for_incomplete_or_damaged_history(isolated, damage):
    client, calls = isolated
    _seed()
    if damage in {"working", "error"}:
        batch_store.mark_batch(BATCH, damage)
    else:
        with library._transaction() as db:
            if damage == "duplicate":
                db.execute("UPDATE batch_queue_items SET source=? WHERE job_id=?", (URLS[0], IDS[1]))
            elif damage == "noncanonical":
                db.execute("UPDATE batch_queue_items SET source=? WHERE job_id=?", (URLS[1]+"?x=1", IDS[1]))
            elif damage == "unreadable":
                db.execute("UPDATE batch_queue_items SET error=CAST(X'FF' AS TEXT) WHERE job_id=?", (IDS[1],))
            else:
                db.execute("UPDATE batch_queue_items SET error='' WHERE job_id=?", (IDS[1],))
    before = _snapshot()
    assert client.get(f"/api/batches/{BATCH}").json()["failed_sources"] == []
    assert _snapshot() == before and not calls


def _all_failed_batch(isolated):
    client, calls = isolated
    artifact = os.environ.get("LINKSCRIBE_FAILED_BATCH_ARTIFACT")
    if artifact:
        raw = Path(artifact).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == "fd4f616360dd769897535f6d7a5ea240e3842069673b630592cf26fdc473287a"
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            report = json.loads(archive.read("provider-report.json"))
            assert report["mixed_batch"]["status"] == "fail"
            actual = report["mixed_batch"]["final_batch"]
            assert actual["failed"] == actual["total"] == 2
            library.DB_FILE.write_bytes(archive.read("library.sqlite3"))
        bid = actual["id"]
        links = [item["source"] for item in actual["jobs"]]
    else:
        bid, links = BATCH, URLS[:2]
        batch_store.create(bid, [dict(id=i, source=u, title=u) for i, u in zip(IDS, links)], OPTIONS)
        for i in IDS[:2]:
            batch_store.mark_item(i, "error", error="Provider unavailable")
        batch_store.mark_batch(bid, "done")
    detail = client.get(f"/api/batches/{bid}").json()
    assert detail["failed_sources"] == links
    with zipfile.ZipFile(io.BytesIO(client.get(f"/api/batches/{bid}/download").content)) as archive:
        assert archive.namelist() == ["batch-report.json"]
        report = json.loads(archive.read("batch-report.json"))
        assert report["failed"] == report["total"] == 2
        assert [item["source"] for item in report["items"]] == links
    return bid, links


def test_all_failed_archive_and_restart(isolated):
    bid, links = _all_failed_batch(isolated)
    before = _snapshot()
    client, calls = isolated
    app.jobs.clear(); app.batches.clear()
    assert client.get(f"/api/batches/{bid}").json()["failed_sources"] == links
    assert _snapshot() == before and not calls


@pytest.mark.skipif(not os.environ.get("LINKSCRIBE_BROWSER_EXECUTABLE"), reason="Explicit Chromium executable required")
def test_prepare_failed_links_in_real_browser(isolated, monkeypatch):
    from playwright import sync_api as pw
    bid, links = _all_failed_batch(isolated)
    client, calls = isolated
    old = deepcopy(batch_store.get(bid))
    before = _snapshot()
    requests = []
    with pw.sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.environ["LINKSCRIBE_BROWSER_EXECUTABLE"], args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.set_default_timeout(5000)
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        def bridge(_source, path, method, headers, body):
            assert path.startswith("/api/")
            requests.append((method, path))
            response = client.request(method, path, headers=headers, content=body)
            return {"status": response.status_code, "body": response.text}
        page.expose_binding("qaRequest", bridge)
        html = client.get("/").text
        setup = """<script>
        window.fetch=async(path,options={})=>{
          let headers={...options.headers},body=options.body||null;
          if(body instanceof FormData){body=new URLSearchParams(body).toString();headers['Content-Type']='application/x-www-form-urlencoded';}
          const result=await window.qaRequest(path,options.method||'GET',headers,body);
          return new Response(result.body,{status:result.status,headers:{'Content-Type':'application/json'}});
        };
        </script>"""
        page.set_content(html.replace("<script>\n(() => {", setup+"<script>\n(() => {", 1))
        page.locator("#tab-batch").click()
        page.locator("#batch-urls").fill("https://vimeo.com/987654321")
        page.locator("#mode").select_option("audio")
        page.locator("#language").select_option("el")
        page.locator("#consent").check()
        page.locator("#tab-library").click()
        page.locator("#saved-batches").get_by_role("button", name="View").click()
        pw.expect(page.locator("#batch-retry-note")).to_contain_text("No items completed successfully")
        pw.expect(page.locator("#batch-download a")).to_have_text("↓ Download batch report (ZIP)")
        prepare = page.get_by_role("button", name="Prepare failed links for a new batch")
        page.once("dialog", lambda d: d.dismiss())
        prepare.click()
        pw.expect(page.locator("#tab-library")).to_have_attribute("aria-selected", "true")
        assert page.locator("#batch-urls").input_value() == "https://vimeo.com/987654321"
        assert page.locator("#consent").is_checked()
        page.once("dialog", lambda d: d.accept())
        prepare.click()
        pw.expect(page.locator("#tab-batch")).to_have_attribute("aria-selected", "true")
        pw.expect(page.locator("#batch-urls")).to_have_value("\n".join(links))
        pw.expect(page.locator("#batch-count")).to_have_text("2")
        pw.expect(page.locator("#consent")).not_to_be_checked()
        pw.expect(page.locator("#language")).to_have_value("el")
        pw.expect(page.locator("#mode")).to_have_value("audio")
        pw.expect(page.locator("#status-detail")).to_contain_text("Access restrictions still apply")
        page.locator("#submit").click()
        assert not any(m == "POST" for m, _ in requests)
        assert _snapshot() == before and not calls
        for width in (390, 320):
            page.set_viewport_size({"width": width, "height": 800})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        # Observe the actual scheduled callback reaching the worker boundary,
        # rather than requiring the executor to receive a particular function.
        forwarded = []
        monkeypatch.setattr(app, "_guarded_batch", lambda *args: forwarded.append(args))
        page.locator("#consent").check()
        page.locator("#submit").click()
        pw.expect(page.locator("#status-title")).to_have_text("Batch in progress")
        assert len(calls) == 1 and not forwarded
        dispatch, args = calls[0]
        assert args[0] != bid and [source.url for source in args[1]] == links
        assert args[2:5] == ("audio", "el", "small")
        dispatch(*args)
        assert forwarded == [args]
        assert batch_store.get(bid) == old
        assert not errors, errors
        browser.close()
