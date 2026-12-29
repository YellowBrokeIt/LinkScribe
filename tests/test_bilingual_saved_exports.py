"""Per-target exports of validated bilingual saved records and browser comparison."""
from copy import deepcopy
import hashlib
import io
import json
import os
import time
from pathlib import Path
import zipfile

import pytest
from fastapi.testclient import TestClient

import app
import library
import library_backup


@pytest.fixture
def bilingual(tmp_path, monkeypatch):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "source.sqlite3")
    monkeypatch.setattr(app, "DATA_DIR", tmp_path / "jobs")
    monkeypatch.setattr(app, "jobs", {})
    monkeypatch.setattr(app, "batches", {})
    source = [{"start": i * 2.0, "end": i * 2.0 + 1.5,
               "speaker": "Speaker 1", "text": f"Owned source {i + 1}."} for i in range(35)]
    outputs = {"en": deepcopy(source), "el": [{**s, "text": f"Ελληνικό κείμενο {i + 1}.\n<b>literal</b>"}
                                              for i, s in enumerate(source)]}
    job = app._new_job("uploaded:bilingual.wav", "Bilingual record")
    app._write_exports(job.id, source, "en", "saved", translations=outputs)
    yield job, source, outputs


def _check_exports(client, prefix, record):
    components = app._exports(record, include_zip=False)
    for language in record["translations"]:
        for fmt in ("txt", "srt", "vtt", "json"):
            name = f"translation_{language}.{fmt}"
            response = client.get(f"{prefix}/translation_{language}_{fmt}")
            if language == "el" and fmt == "srt":
                assert response.status_code == 422 and library.SRT_MARKUP_TEXT_MESSAGE in response.json()["detail"]
                assert name not in components
                assert f"{name} unavailable: {library.SRT_MARKUP_TEXT_MESSAGE}" in components["export-notes.txt"].decode()
                continue
            assert response.status_code == 200, (name, response.text)
            assert response.content == components[name]
            assert f'filename="{name}"' in response.headers["content-disposition"]
    with zipfile.ZipFile(io.BytesIO(client.get(prefix + "/zip").content)) as archive:
        assert {name: archive.read(name) for name in archive.namelist()} == components


def test_dual_target_routes_and_restore(bilingual, tmp_path, monkeypatch):
    job, source, outputs = bilingual
    record = library.get(job.id)
    assert record["translations"] == outputs
    client = TestClient(app.app)
    details = client.get(f"/api/jobs/{job.id}").json()["extras"]
    assert details["translation_languages"] == ["en", "el"]
    assert details["translation_language"] == "en"  # Legacy clients retain the first target.
    for prefix in (f"/api/jobs/{job.id}/download", f"/api/library/{job.id}/download"):
        # The old ambiguous route stays ambiguous; choose an exact language.
        for fmt in ("txt", "srt", "vtt", "json"):
            assert client.get(f"{prefix}/translation_{fmt}").status_code == 404
        _check_exports(client, prefix, record)
        for route in ("translation_fr_txt", "translation_en_zip", "translation_en_", "translation_el_en_txt"):
            assert client.get(f"{prefix}/{route}").status_code == 404
    backup, count = library_backup.make_backup()
    assert count == 1
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "restored.sqlite3")
    assert library_backup.restore_backup(backup)["imported"] == 1
    app.jobs.clear()
    restored = library.get(job.id)
    assert restored == record
    _check_exports(client, f"/api/library/{job.id}/download", restored)
    path = f"/api/library/{job.id}"
    edit = {"title": "Renamed", "expected_updated_at": restored["updated_at"],
            "segments": [{"text": s["text"], "speaker": s.get("speaker", "")} for s in source]}
    assert client.put(path, json=edit).status_code == 200
    renamed = library.get(job.id)
    assert renamed["translations"] == outputs
    _check_exports(client, path + "/download", renamed)
    edit["expected_updated_at"] = renamed["updated_at"]
    edit["segments"][0]["text"] = "Corrected original."
    assert client.put(path, json=edit).status_code == 200
    assert library.get(job.id)["translations"] == {}
    for language in outputs:
        for fmt in ("txt", "srt", "vtt", "json"):
            assert client.get(f"{path}/download/translation_{language}_{fmt}").status_code == 404


def test_single_target_legacy_and_specific_routes(bilingual):
    _, source, outputs = bilingual
    job = app._new_job("uploaded:single.wav", "Single target record")
    app._write_exports(job.id, source, "en", "saved", translations={"el": outputs["el"]})
    client = TestClient(app.app)
    for prefix in (f"/api/jobs/{job.id}/download", f"/api/library/{job.id}/download"):
        for fmt in ("txt", "srt", "vtt", "json"):
            legacy = client.get(f"{prefix}/translation_{fmt}")
            explicit = client.get(f"{prefix}/translation_el_{fmt}")
            if fmt == "srt":
                assert explicit.status_code == legacy.status_code == 422
                assert library.SRT_MARKUP_TEXT_MESSAGE in explicit.json()["detail"]
            else:
                assert explicit.status_code == legacy.status_code == 200
            assert explicit.content == legacy.content
            assert client.get(f"{prefix}/translation_en_{fmt}").status_code == 404


@pytest.fixture
def browser_page():
    executable = os.environ.get("LINKSCRIBE_BROWSER_EXECUTABLE")
    if not executable:
        pytest.skip("Explicit browser executable required for optional Chromium test")
    from playwright import sync_api as pw
    with TestClient(app.app) as client, pw.sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=executable, args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.set_default_timeout(5000)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))

        def bridge(_source, path, method, headers, body):
            assert path.startswith("/api/")
            response = client.request(method, path, headers=headers, content=body)
            return {"status": response.status_code, "body": response.text}

        page.expose_binding("qaRequest", bridge)
        html = client.get("/").text
        setup = """<script>
        window.fetch = async (path, options={}) => {
          const headers = {...options.headers};
          let body = options.body || null;
          if(body instanceof FormData){
            body = new URLSearchParams(body).toString();
            headers['Content-Type'] = 'application/x-www-form-urlencoded';
          }
          const result = await window.qaRequest(path, options.method || 'GET', headers, body);
          if(options.method === 'PUT' && window.holdSave) await new Promise(resolve => window.releaseSave = resolve);
          return new Response(result.body, {status: result.status, headers: {'Content-Type':'application/json'}});
        };
        </script>"""
        html = html.replace("<script>\n(() => {", setup + "<script>\n(() => {", 1)
        before, after = html.rsplit("})();", 1)
        page.set_content(before + "window.qaShowResults=showResults;})();" + after)
        page.locator("#tab-library").click()
        yield client, page, pw
        assert not errors, errors
        browser.close()


def _open_record(page, pw, title):
    page.locator("#library-search").fill(title)
    page.locator("#library-search").press("Enter")
    page.locator(".library-item").filter(has_text=title).get_by_role("button", name="Open / edit").click()
    pw.expect(page.locator("#edit-title")).to_have_value(title)


def _visible_outputs(page, pw, record, first):
    rows = page.locator("#editor-rows .segment-row")
    for index in range(first, min(first + 30, len(record["segments"]))):
        row = rows.nth(index - first)
        pw.expect(row.locator("textarea")).to_have_value(record["segments"][index]["text"])
        pw.expect(row.locator(".segment-translation")).to_have_count(len(record["translations"]))
        for lang, items in record["translations"].items():
            name = "English" if lang == "en" else "Greek"
            section = row.get_by_role("region", name=f"Saved {name} output for segment {index + 1}")
            assert section.locator("p").text_content() == items[index]["text"]
            pw.expect(section.locator("p")).to_have_attribute("lang", lang)


def test_dual_target_browser_comparison_and_save_race(bilingual, browser_page):
    job, source, outputs = bilingual
    client, page, pw = browser_page
    _open_record(page, pw, "Bilingual record")
    note = page.locator("#editor-translation-note")
    pw.expect(note).to_be_visible()
    pw.expect(note).to_contain_text("unsaved edits")
    record = library.get(job.id)
    _visible_outputs(page, pw, record, 0)
    for lang in outputs:
        for fmt in ("txt", "srt", "vtt", "json"):
            name = "English" if lang == "en" else "Greek"
            link = page.locator("#editor-downloads").get_by_role("link", name=f"↓ {name} {fmt.upper()}")
            pw.expect(link).to_have_attribute("href", f"/api/library/{job.id}/download/translation_{lang}_{fmt}")
    pw.expect(page.locator(".segment-translation b")).to_have_count(0)
    page.locator("#editor-next").click()
    _visible_outputs(page, pw, record, 30)
    for width in (390, 320):
        page.set_viewport_size({"width": width, "height": 800})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator("#edit-title").fill("Renamed bilingual")
    page.locator("#editor-save").click()
    pw.expect(page.locator("#editor-message")).to_contain_text("preserved")
    _visible_outputs(page, pw, record, 30)
    # The backend clears the saved translations while a newer local edit is
    # made before the PUT receipt returns. Old displayed output must disappear
    # even though the editor's textarea rows must not be reconstructed.
    field = page.get_by_label("Text of segment 35", exact=True)
    field.fill("First saved correction.")
    page.evaluate("window.holdSave = true")
    page.locator("#editor-save").click()
    page.wait_for_function("typeof window.releaseSave === 'function'")
    field.fill("Newer unsaved correction.")
    page.evaluate("window.releaseSave(); window.holdSave = false")
    pw.expect(page.locator("#editor-message")).to_contain_text("newer edits")
    pw.expect(field).to_have_value("Newer unsaved correction.")
    pw.expect(note).to_be_hidden()
    pw.expect(page.locator(".segment-translation")).to_have_count(0)
    pw.expect(page.locator("#editor-downloads a[href*='translation_']")).to_have_count(0)
    actual = client.get(f"/api/library/{job.id}").json()
    assert actual["segments"][-1]["text"] == "First saved correction."
    assert actual["translations"] == {}


def test_dual_target_live_result_when_saved_detail_unavailable(bilingual, browser_page):
    job, source, outputs = bilingual
    client, page, pw = browser_page
    page.locator("#tab-link").click()
    details = client.get(f"/api/jobs/{job.id}").json()
    # Fail only the optional hydration. The real status and download routes
    # still use the app and SQLite; no model invocation or stored text change.
    page.evaluate("""id=>{
        const fetchOriginal=window.fetch;
        window.fetch=(path, options)=>path===`/api/library/${id}`
            ? Promise.resolve(new Response('{}',{status:503}))
            : fetchOriginal(path,options);
    }""", job.id)
    page.evaluate("job=>window.qaShowResults(job)", details)
    pw.expect(page.locator("#results")).to_be_visible()
    pw.expect(page.locator("#result-actions")).to_contain_text("Saved details unavailable")
    links = page.locator("#downloads a[href*='translation_']")
    pw.expect(links).to_have_count(8)
    for language in outputs:
        name = "English" if language == "en" else "Greek"
        for fmt in ("txt", "srt", "vtt", "json"):
            link = page.locator("#downloads").get_by_role("link", name=f"↓ {name} {fmt.upper()}")
            href = f"/api/library/{job.id}/download/translation_{language}_{fmt}"
            pw.expect(link).to_have_attribute("href", href)
            assert client.get(href).status_code == 200
    for width in (390, 320):
        page.set_viewport_size({"width": width, "height": 800})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert library.get(job.id)["translations"] == outputs


def test_visible_completed_downloads_survive_job_expiry(bilingual, browser_page):
    job, source, outputs = bilingual
    client, page, pw = browser_page
    page.locator("#tab-link").click()
    details = client.get(f"/api/jobs/{job.id}").json()
    page.evaluate("job=>window.qaShowResults(job)", details)
    pw.expect(page.locator("#results")).to_be_visible()
    links = page.locator("#downloads a")
    pw.expect(links).to_have_count(13)
    urls = links.evaluate_all("links=>links.map(a=>a.getAttribute('href'))")
    original = {url: client.get(url).content for url in urls}
    assert all(original.values())
    job.finished_at = time.time() - app.JOB_TTL - 1
    assert client.get(f"/api/jobs/{job.id}").status_code == 404
    assert job.id not in app.jobs
    for url in urls:
        response = client.get(url)
        assert response.status_code == 200, url
        assert response.content == original[url]
        assert url.startswith(f"/api/library/{job.id}/download/")
    assert library.get(job.id)["translations"] == outputs
    assert client.delete(f"/api/library/{job.id}").status_code == 200
    assert all(client.get(url).status_code == 404 for url in urls)


def test_retained_native_translation_presentation(tmp_path, monkeypatch, bilingual, browser_page):
    artifact = os.environ.get("LINKSCRIBE_TRANSLATION_ARTIFACT")
    if not artifact:
        pytest.skip("Optional retained actual native output artifact not supplied")
    frozen = {
        "6736925feced37e5272196649e486ec41a8df5b1a4a110f58839d7982dab9a97": "b656a553bed939c59d640229550f9dcf38001d48",
        "e85c53946164b313f1d849b9ead780f1655ff6efcc75589e9229e31532aba9e0": "44194ccc3be2ed42ae7c6226f85b4595ccac4f99",
    }
    digest = hashlib.sha256(Path(artifact).read_bytes()).hexdigest()
    assert digest in frozen
    with zipfile.ZipFile(artifact) as archive:
        report = json.loads(archive.read("translation-evaluation.json"))
    assert report["source"]["git_commit"] == frozen[digest]
    assert report["complete"] and report["corpus_complete"]
    assert len(report["cases"]) == 12
    assert report["counts"] == {"pass": 8, "review": 2, "fail": 0, "error": 2, "incomplete": 0}
    assert sum(case["translation"] is not None for case in report["cases"]) == 10
    client, page, pw = browser_page
    ids = []
    for case in report["cases"]:
        identifier = hashlib.sha256(case["id"].encode()).hexdigest()[:32]
        output = {case["target_language"]: case["translation"]} if case["translation"] is not None else {}
        library.save(identifier, "uploaded:retained-case.wav", case["id"], case["source_language"],
                     "saved", case["segments"], output)
        ids.append(identifier)
    backup, count = library_backup.make_backup()
    assert count == 13
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "actual-restored.sqlite3")
    assert library_backup.restore_backup(backup)["imported"] == count
    app.jobs.clear()
    for identifier, case in zip(ids, report["cases"]):
        record = library.get(identifier)
        assert record["segments"] == case["segments"]
        _open_record(page, pw, case["id"])
        _visible_outputs(page, pw, record, 0)
        if case["translation"] is not None:
            assert record["translations"] == {case["target_language"]: case["translation"]}
            _check_exports(client, f"/api/library/{identifier}/download", record)
        else:
            pw.expect(page.locator("#editor-translation-note")).to_be_hidden()
            pw.expect(page.locator("#editor-downloads a[href*='translation_']")).to_have_count(0)
            assert record["translations"] == {}
        page.locator("#editor-close").click()


def test_completed_link_result_specific_target(bilingual, browser_page, monkeypatch):
    _, source, outputs = bilingual
    client, page, pw = browser_page
    monkeypatch.setattr(app, "_captions", lambda *_: (deepcopy(source), "en"))
    monkeypatch.setattr(app, "translate_segments", lambda *a, **k: deepcopy(outputs["el"]))
    page.locator("#tab-link").click()
    page.locator("#url").fill("https://www.youtube.com/watch?v=QaBiling001")
    page.locator("#mode").select_option("captions")
    page.locator("#target-language").select_option("el")
    page.locator("#consent").check()
    page.locator("#submit").click()
    pw.expect(page.locator("#results")).to_be_visible(timeout=20000)
    record = next(item for item in client.get("/api/library").json()["items"] if item["title"] != "Bilingual record")
    root = f"/api/library/{record['id']}/download"
    for fmt in ("txt", "srt", "vtt", "json"):
        link = page.locator("#downloads").get_by_role("link", name=f"↓ Greek {fmt.upper()}")
        pw.expect(link).to_have_attribute("href", f"{root}/translation_el_{fmt}")
        assert client.get(f"{root}/translation_el_{fmt}").status_code == 200
    pw.expect(page.locator("#downloads a[href*='translation_en_']")).to_have_count(0)
    page.locator("#result-actions").get_by_role("button", name="Open in library / edit").click()
    pw.expect(page.locator("#editor-translation-note")).to_be_visible()
    _visible_outputs(page, pw, library.get(record["id"]), 0)


def test_single_target_editor_full_saved_workflow(bilingual, browser_page, tmp_path, monkeypatch):
    """The hosted smoke's formerly failing single-target library sequence.

    This independent DOM/ASGI/SQLite control uses owned stored text, not new
    model inference, browser HTTP transport or provider access.
    """
    _, source, outputs = bilingual
    client, page, pw = browser_page
    identifier = "f" * 32
    title = "Owned editor fixture: 35 segments"
    source = deepcopy(source)
    source[0]["text"] = "Owned QA fixture. Zebra docket stays searchable."
    summary = {"summary": "Owned fixture summary; not model output.",
               "key_points": ["Tests editor pagination and exports."],
               "chapters": [{"start": 0, "title": "Opening"},
                            {"start": 68, "title": "Final segment"}]}
    library.save(identifier, "owned-ui-fixture", title, "en", "owned_ui_fixture",
                 source, {"el": outputs["el"]}, summary)
    prefix = f"/api/library/{identifier}/download"

    def check_downloads(record):
        nav = page.locator("#editor-downloads")
        pw.expect(nav.locator('a[href*="/download/translation_"]')).to_have_count(4)
        pw.expect(nav.locator('a[href$="/download/translation_srt"]')).to_have_count(0)
        for fmt in ("txt", "srt", "vtt", "json"):
            link = nav.get_by_role("link", name=f"↓ Greek {fmt.upper()}")
            specific = f"{prefix}/translation_el_{fmt}"
            pw.expect(link).to_have_attribute("href", specific)
            actual = client.get(specific)
            legacy = client.get(f"{prefix}/translation_{fmt}")
            assert actual.status_code == legacy.status_code == 200
            assert actual.content == legacy.content
            assert actual.content == app._exports(record, include_zip=False)[f"translation_el.{fmt}"]
        _visible_outputs(page, pw, record, 0)

    page.locator("#library-search").fill("Zebra docket")
    page.locator("#library-refresh").click()
    pw.expect(page.locator("#library-items .library-item")).to_have_count(1)
    page.locator("#library-items button").click()
    pw.expect(page.locator("#editor-page-label")).to_have_text("Segments 1–30 of 35")
    check_downloads(library.get(identifier))
    page.locator("#editor-highlights").click()
    pw.expect(page.locator("#editor-message")).to_contain_text("Source highlights saved")
    original = library.get(identifier)
    assert original["highlights"] is not None
    page.locator("#edit-title").fill("Renamed owned fixture")
    page.locator("#editor-save").click()
    pw.expect(page.locator("#editor-message")).to_contain_text("were preserved")
    renamed = library.get(identifier)
    assert renamed == {**original, "title": "Renamed owned fixture", "updated_at": renamed["updated_at"]}
    assert renamed["updated_at"] > original["updated_at"]
    check_downloads(renamed)
    pw.expect(page.locator('#editor-downloads a[href$="/download/summary_md"]')).to_have_count(1)
    pw.expect(page.locator('#editor-downloads a[href$="/download/highlights_md"]')).to_have_count(1)
    page.locator("#edit-title").fill("Edited owned fixture — English and Ελληνικά")
    page.get_by_label("Text of segment 1", exact=True).fill("Edited first segment. Keep 12 records and the word ζέβρα.")
    page.get_by_label("Speaker of segment 1", exact=True).fill("Alex")
    page.locator("#editor-next").click()
    pw.expect(page.locator("#editor-page-label")).to_have_text("Segments 31–35 of 35")
    page.get_by_label("Text of segment 35", exact=True).fill("Edited final segment remains saved.")
    page.locator("#editor-prev").click()
    pw.expect(page.get_by_label("Text of segment 1", exact=True)).to_have_value("Edited first segment. Keep 12 records and the word ζέβρα.")
    page.locator("#editor-save").click()
    pw.expect(page.locator("#editor-message")).to_contain_text("Saved.")
    pw.expect(page.locator("#editor-downloads a")).to_have_count(5)
    pw.expect(page.locator("#editor-rows .segment-translation")).to_have_count(0)
    for fmt in ("txt", "srt", "vtt", "json"):
        assert client.get(f"{prefix}/translation_el_{fmt}").status_code == 404
        assert client.get(f"{prefix}/translation_{fmt}").status_code == 404
    edited = library.get(identifier)
    assert edited["translations"] == {} and edited["summary"] is None and edited["highlights"] is None
    assert edited["segments"][0]["speaker"] == "Alex"
    assert edited["segments"][-1]["text"] == "Edited final segment remains saved."
    assert "Edited final segment" in client.get(f"{prefix}/txt").text
    page.locator("#editor-highlights").click()
    pw.expect(page.locator("#editor-message")).to_contain_text("Source highlights saved")
    from source_highlights import validate_highlights
    final = library.get(identifier)
    validate_highlights(final["highlights"], final["segments"])
    archive, count = library_backup.make_backup()
    assert count == 2
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "restored-single.sqlite3")
    assert library_backup.restore_backup(archive)["imported"] == count
    app.jobs.clear()
    page.locator("#editor-close").click()
    _open_record(page, pw, final["title"])
    assert library.get(identifier) == final
    pw.expect(page.locator("#editor-highlights-result")).to_be_visible()
    pw.expect(page.locator("#editor-translation-note")).to_be_hidden()
    pw.expect(page.locator('#editor-downloads a[href*="/download/translation_"]')).to_have_count(0)


@pytest.mark.parametrize("archive_kind", ["job", "library", "batch"])
def test_export_archives_are_clock_independent(bilingual, monkeypatch, archive_kind):
    """Repeated downloads preserve bytes, not just members, across clock changes."""
    from types import SimpleNamespace

    job, _, outputs = bilingual
    record = library.get(job.id)
    components = app._exports(record, include_zip=False)
    if archive_kind == "batch":
        batch_id, failed_id = "a" * 32, "b" * 32
        app.batch_store.create(batch_id, [
            {"id": job.id, "source": record["source"], "title": record["title"]},
            {"id": failed_id, "source": "owned:unavailable", "title": "Failed item"},
        ], {})
        assert app.batch_store.mark_item(job.id, "done", library_id=job.id) == "done"
        app.batch_store.mark_item(failed_id, "error", error="Acquisition failed")
        app.batch_store.mark_batch(batch_id, "done")
        url = f"/api/batches/{batch_id}/download"
        expected = {f"01_{job.id[:8]}/{name}": data for name, data in components.items()}
    else:
        root = "jobs" if archive_kind == "job" else "library"
        url = f"/api/{root}/{job.id}/download/zip"
        expected = components

    # Change only the ZIP module's clock, not the job TTL or SQLite timestamps.
    # No sleep or dependency on crossing a two-second DOS timestamp boundary.
    clock = [1700000000]
    monkeypatch.setattr(zipfile, "time", SimpleNamespace(
        time=lambda: clock[0], localtime=time.gmtime))
    client = TestClient(app.app)
    first = client.get(url)
    assert first.status_code == 200
    clock[0] = 1760000000
    if archive_kind != "job":
        app.jobs.clear()
        app.batches.clear()
    second = client.get(url)
    assert second.status_code == 200
    assert second.content == first.content
    with zipfile.ZipFile(io.BytesIO(second.content)) as archive:
        assert archive.testzip() is None
        actual = {name: archive.read(name) for name in archive.namelist()}
        if archive_kind == "batch":
            report = json.loads(actual.pop("batch-report.json"))
            assert report["total"] == report["completed"] == 2
            assert report["failed"] == 1
            assert report["items"][0]["library_id"] == job.id
            assert report["items"][1]["error"] == "Acquisition failed"
        assert actual == expected
        assert all(info.compress_type == zipfile.ZIP_DEFLATED
                   and info.date_time == (1980, 1, 1, 0, 0, 0)
                   for info in archive.infolist())
    assert library.get(job.id) == record
    assert record["translations"] == outputs
