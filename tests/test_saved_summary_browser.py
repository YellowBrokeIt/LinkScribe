"""Real Chromium + ASGI/SQLite summary navigation, no native inference claim.

Run explicitly with LINKSCRIBE_BROWSER_EXECUTABLE=/usr/bin/chromium pytest -q
    tests/test_saved_summary_browser.py
Playwright is optional; no network or new model is required.
"""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import shutil
import zipfile

import pytest
from fastapi.testclient import TestClient

import app
import library
import library_backup


def _replayed_long_summary(artifact, monkeypatch):
    """Use the retained native transport, not a new inference or a quality claim."""
    import enhancements as e
    import evaluate_summary_quality as qa

    assert hashlib.sha256(Path(artifact).read_bytes()).hexdigest() == "67caa4b6257099a468d1af74e326d5d1dfa1eb78770fdd4608d246b40d924b67"
    with zipfile.ZipFile(artifact) as archive:
        report_bytes = archive.read("summary-evaluation.json")
        report = json.loads(report_bytes)
        memory = json.loads(archive.read("summary-memory.json"))
        scope = json.loads(archive.read("scope.json"))
    assert hashlib.sha256(report_bytes).hexdigest() == memory["summary_report_sha256"]
    assert report["source_before"]["git_commit"] == "2bdbac5c7f0042edb9b64b7f88ededd4fbc99161"
    assert scope["bounded_scope_passed"] and scope["after"]["peak"] == 6442450944
    case, = report["cases"]
    source, old, requests = case["fixture"], case["record"], case["requests"]
    segments = deepcopy(source["segments"])
    observed = []

    def transport(path, request, *, timeout):
        event = requests[len(observed)]
        assert path == "/api/chat" and request == event["request"] and timeout == event["timeout_seconds"]
        observed.append(path)
        return deepcopy(event["response_json"])

    with monkeypatch.context() as mp:
        mp.setenv("LINKSCRIBE_OLLAMA_MODEL", "qwen3:4b")
        mp.setenv("LINKSCRIBE_OLLAMA_THREADS", "4")
        mp.delenv("LINKSCRIBE_OLLAMA_SUMMARY_MODEL", raising=False)
        mp.delenv("LINKSCRIBE_OLLAMA_RETAIN_MODELS", raising=False)
        mp.setattr(e, "local_ollama_json", transport)
        result = e.summarize_segments(segments, "el")
    assert len(observed) == len(requests) == 33
    assert segments == source["segments"] == old["segments"]
    addition = ("\n\nΠρογενέστερο απόσπασμα πηγής (αυτούσιο, όχι περίληψη):\n"
                '[45.5s] [speaker="Speaker 1"] Βρήκε 24 επιπλέον αντίγραφα εικόνων '
                "που υπήρχαν ήδη στη συλλογή, οπότε οι διαφορετικές φωτογραφίες ήταν 72.")
    assert result == {**old["summary"], "summary": old["summary"]["summary"] + addition}
    chunks = e._summary_source_chunks(segments, source_language="el")
    effective = qa.effective_summary_requests(source, requests, chunks)
    assert qa.source_requests_preserve_source(source, chunks, requests)
    assert qa.synthesis_inputs_preserved(chunks, effective)
    assert qa.greek_closing_source_projection_preserved(source, chunks, effective, result)
    updated = {**old, "summary": result}
    return updated, {name: digest for name, digest in case["exports"].items() if name.startswith("transcript.")}


@pytest.mark.skipif(not os.environ.get("LINKSCRIBE_BROWSER_EXECUTABLE"),
                    reason="Explicit browser executable required for this optional local test")
def test_saved_summary_source_navigation(tmp_path, monkeypatch):
    from playwright import sync_api as pw
    executable = os.environ["LINKSCRIBE_BROWSER_EXECUTABLE"]
    assert shutil.which(executable) or Path(executable).is_file()
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    monkeypatch.setattr(app, "DATA_DIR", tmp_path / "jobs")
    app.DATA_DIR.mkdir()
    segments = [{"start": i * 2.0, "end": i * 2.0 + 1.5,
                 "text": f"Owned segment {i + 1}."} for i in range(35)]
    summary = {"summary": 'Draft <img src=x onerror="window.summaryExecuted=true">\nSecond line.',
               "key_points": ["Δεν εγκρίθηκε δημοσίευση."],
               "chapters": [{"start": 0., "title": "Opening"},
                            {"start": 68., "title": "Τελική απόφαση <b>literal</b>"}]}
    # Only the external caption and model boundaries are controlled. The real
    # job, library, editor, downloads and invalidation run unmodified.
    monkeypatch.setattr(app, "_captions", lambda *_: (deepcopy(segments), "el"))
    monkeypatch.setattr(app, "summarize_segments", lambda *a, **k: deepcopy(summary))
    monkeypatch.setattr(app, "jobs", {})
    monkeypatch.setattr(app, "batches", {})
    with TestClient(app.app) as client, pw.sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=executable, args=["--no-sandbox"])
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()
        page.set_default_timeout(5000)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        # Isolated DOM/ASGI bridge: this deliberately does not exercise browser
        # HTTP, CORS or multipart encoding. Actual API handlers and SQLite run.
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
          return new Response(result.body, {status: result.status, headers: {'Content-Type':'application/json'}});
        };
        </script>"""
        html = html.replace("<script>\n(() => {", setup + "<script>\n(() => {", 1)
        page.set_content(html)
        page.locator("#url").fill("https://www.youtube.com/watch?v=QaSummary01")
        page.locator("#mode").select_option("captions")
        page.locator("#summary").check()
        page.locator("#consent").check()
        page.locator("#submit").click()
        result = page.locator("#summary-result")
        pw.expect(result).to_be_visible(timeout=20000)
        pw.expect(result.locator(".summary-prose")).to_have_text(summary["summary"], use_inner_text=True)
        pw.expect(result.locator("li")).to_have_text(summary["key_points"])
        pw.expect(result.locator("img,b")).to_have_count(0)
        assert not page.evaluate("Boolean(window.summaryExecuted)")
        result.get_by_role("button", name="01:08 · Τελική απόφαση <b>literal</b> · View source segment 35").click()
        saved = page.locator("#editor-summary-result")
        pw.expect(saved).to_be_visible()
        pw.expect(page.get_by_label("Text of segment 35", exact=True)).to_be_focused()
        pw.expect(page.locator("#editor-page-label")).to_have_text("Segments 31–35 of 35")
        item, = client.get("/api/library").json()["items"]
        path = "/api/library/" + item["id"]
        assert client.get(path).json()["summary"] == summary
        assert client.get(path + "/download/summary_json").json() == summary
        # An unrelated chapter remains navigable, but a stale chapter may not
        # pretend its edited source is still the saved summary context.
        page.get_by_label("Text of segment 35", exact=True).fill("Unsaved correction.")
        saved.get_by_role("button", name="00:00 · Opening · View source segment 1").click()
        pw.expect(page.get_by_label("Text of segment 1", exact=True)).to_be_focused()
        saved.get_by_role("button", name="01:08 · Τελική απόφαση <b>literal</b> · View source segment 35").click()
        pw.expect(page.locator("#editor-message")).to_contain_text("requested chapter is no longer available")
        pw.expect(page.locator("#editor-page-label")).to_have_text("Segments 1–30 of 35")
        page.locator("#editor-next").click()
        pw.expect(page.get_by_label("Text of segment 35", exact=True)).to_have_value("Unsaved correction.")
        page.get_by_label("Text of segment 35", exact=True).fill(segments[-1]["text"])
        page.locator("#edit-title").fill("Renamed summary record")
        page.locator("#editor-save").click()
        pw.expect(page.locator("#editor-message")).to_contain_text("preserved")
        pw.expect(saved).to_be_visible()
        assert client.get(path).json()["summary"] == summary
        # Reopen through the saved library, not the live job.
        page.set_content(html)
        page.locator("#tab-library").click()
        page.locator("#library-items").get_by_role("button", name="Open / edit").click()
        pw.expect(saved).to_be_visible()
        for width in (390, 320):
            page.set_viewport_size({"width": width, "height": 800})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        saved.get_by_role("button", name="01:08 · Τελική απόφαση <b>literal</b> · View source segment 35").click()
        page.get_by_label("Text of segment 35", exact=True).fill("Saved correction.")
        page.locator("#editor-save").click()
        pw.expect(page.locator("#editor-message")).to_contain_text("cleared")
        pw.expect(saved).to_be_hidden()
        pw.expect(saved.locator("button")).to_have_count(0)
        assert client.get(path).json()["summary"] is None
        assert client.get(path + "/download/summary_json").status_code == 404
        # Legacy empty summary objects are admitted by the library validator.
        with library._transaction() as connection:
            connection.execute("UPDATE transcripts SET summary=? WHERE id=?", ("{}", item["id"]))
        page.locator("#editor-close").click()
        page.locator("#library-items").get_by_role("button", name="Open / edit").click()
        pw.expect(page.get_by_label("Text of segment 1", exact=True)).to_be_visible()
        pw.expect(saved).to_be_hidden()
        assert client.get(path).json()["summary"] == {}
        # Optional retained real model artifact: presentation only, not a
        # semantic approval. Verify exact source hash before importing.
        artifact = os.environ.get("LINKSCRIBE_SUMMARY_ARTIFACT")
        long_artifact = os.environ.get("LINKSCRIBE_LONG_SUMMARY_ARTIFACT")
        if artifact or long_artifact:
            actual = []
            original_exports = {}
            if artifact:
                data = Path(artifact).read_bytes()
                assert hashlib.sha256(data).hexdigest() == "9764512d0e607a48c1e717539f7bde316250a8c9f56fbe18a94bea7519e321fd"
                with zipfile.ZipFile(artifact) as archive:
                    report = json.loads(archive.read("summary-evaluation.json"))
                assert report["source_before"]["git_commit"] == "b656a553bed939c59d640229550f9dcf38001d48"
                actual = [case["record"] for case in report["cases"] if case["record"]["summary"]]
                assert len(actual) == 4
            if long_artifact:
                record, digests = _replayed_long_summary(long_artifact, monkeypatch)
                original_exports[record["id"]] = digests
                actual.append(record)
            for record in actual:
                library.save(record["id"], record["source"], record["title"], record["language"],
                             record["method"], record["segments"], record["translations"], record["summary"],
                             record["processing_metadata"], record["highlights"])
            backup, count = library_backup.make_backup()
            assert count == len(actual) + 1
            monkeypatch.setattr(library, "DB_FILE", tmp_path / "restored.sqlite3")
            assert library_backup.restore_backup(backup)["imported"] == count
            app.jobs.clear()
            page.set_viewport_size({"width": 1440, "height": 900})
            page.set_content(html)
            page.locator("#tab-library").click()
            for record in actual:
                page.locator("#library-search").fill(record["title"])
                page.locator("#library-search").press("Enter")
                row = page.locator(".library-item").filter(has_text=record["title"])
                row.get_by_role("button", name="Open / edit").click()
                expected = record["summary"]
                pw.expect(saved.locator(".summary-prose")).to_have_text(expected["summary"])
                pw.expect(saved.locator("li")).to_have_text(expected["key_points"])
                pw.expect(saved.locator("button")).to_have_count(len(expected["chapters"]))
                for pos, chapter in enumerate(expected["chapters"]):
                    index = next(i for i, segment in enumerate(record["segments"]) if segment["start"] == chapter["start"])
                    saved.locator("button").nth(pos).evaluate("button => button.click()")
                    pw.expect(page.get_by_label(f"Text of segment {index + 1}", exact=True)).to_have_value(record["segments"][index]["text"])
                assert client.get("/api/library/" + record["id"] + "/download/summary_json").json() == expected
                restored = library.get(record["id"])
                assert restored["segments"] == record["segments"]
                exports = app._exports(restored)
                assert json.loads(exports["summary.json"]) == expected
                assert expected["summary"] in exports["summary.md"].decode()
                for name, digest in original_exports.get(record["id"], {}).items():
                    assert hashlib.sha256(exports[name]).hexdigest() == digest
                page.locator("#editor-close").click()
        assert not errors, errors
        browser.close()
