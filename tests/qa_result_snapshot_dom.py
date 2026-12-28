#!/usr/bin/env python3
"""Real SQLite/API fixtures and network-free Chromium result renderer checks.

This does not qualify ASR, model meaning, or a full HTTP/browser session.
Use --html from the exact checkout for release-candidate testing.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile


def fixtures(root):
    sys.path.insert(0, str(root))
    import app
    import library
    from fastapi.testclient import TestClient
    from source_highlights import select_highlights

    identifier = "a" * 32
    path = f"/api/library/{identifier}"
    with tempfile.TemporaryDirectory(prefix="linkscr-result-dom-") as temp:
        previous_db, previous_data = library.DB_FILE, app.DATA_DIR
        previous_job = app.jobs.get(identifier)
        library.DB_FILE = Path(temp) / "library.sqlite3"
        app.DATA_DIR = Path(temp) / "jobs"
        app.DATA_DIR.mkdir()
        try:
            segments = [{"start": 0.0, "end": 1.0, "text": "Old English speech.", "speaker": "Reader A"}]
            library.save(identifier, "owned-fixture", "Original title", "en", "local_audio_ai", segments,
                         translations={"el": [{**segments[0], "text": "Παλαιό κείμενο."}]},
                         summary={"summary": "Owned summary fixture.", "key_points": ["Old point."],
                                  "chapters": [{"start": 0.0, "title": "Old chapter"}]},
                         highlights=select_highlights(segments, "en"),
                         processing_metadata={"warnings": ["Review speaker labels."]})
            workdir = app.DATA_DIR / identifier
            workdir.mkdir()
            app.jobs[identifier] = app.Job(identifier, workdir, "owned-fixture")
            app._complete_job(identifier, library.get(identifier))
            with TestClient(app.app) as client:
                before = client.get(path).json()
                job = client.get(f"/api/jobs/{identifier}").json()
                assert job["status"] == "done" and job["extras"]["summary"] and job["extras"]["highlights"]
                optional = ("summary_md", "highlights_md", "translation_el_txt")
                assert all(client.get(path + "/download/" + code).status_code == 200 for code in optional)
                new_text = "Νέο κείμενο / edited <script>window.resultMarkupExecuted=true</script>"
                edit = client.put(path, json={"title": "Updated τίτλος", "expected_updated_at": before["updated_at"],
                                              "segments": [{"text": new_text, "speaker": "Reader B"}]})
                assert edit.status_code == 200 and edit.json()["source_changed"] is True, edit.text
                after = client.get(path).json()
                assert after["updated_at"] == edit.json()["updated_at"]
                assert after["summary"] is None and after["highlights"] is None and after["translations"] == {}
                assert after["segments"][0] == {**segments[0], "text": new_text, "speaker": "Reader B"}
                assert all(client.get(path + "/download/" + code).status_code == 404 for code in optional)
                text = client.get(path + "/download/txt")
                assert text.status_code == 200 and new_text in text.text and "Old English speech." not in text.text
                return job, before, after
        finally:
            if previous_job is None:
                app.jobs.pop(identifier, None)
            else:
                app.jobs[identifier] = previous_job
            library.DB_FILE, app.DATA_DIR = previous_db, previous_data


def run(root, html_path, executable, output):
    from playwright.sync_api import sync_playwright

    job, before, after = fixtures(root)
    html = html_path.read_text(encoding="utf-8")
    def cut(start, end):
        a = html.index(start)
        return html[a:html.index(end, a)]
    source = "".join(cut(start, end) for start, end in (
        (" function addDownload(", " function jumpEditorReview("),
        (" function sourceTime(", " function rememberEditorSource("),
        (" function verifySavedRecord(", " async function trackJob("),
    ))
    report = {"scope": "real SQLite/API snapshots + isolated production Chromium DOM; no browser HTTP or inference",
              "fixture_api_verified": True, "renderer_sha256": hashlib.sha256(source.encode()).hexdigest(),
              "checks": [], "page_errors": []}
    with sync_playwright() as p:
        launch = {"headless": True, "args": ["--no-sandbox", "--disable-dev-shm-usage"]}
        if executable:
            launch["executable_path"] = executable
        browser = p.chromium.launch(**launch)
        report["browser"] = browser.version
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.on("pageerror", lambda error: report["page_errors"].append(str(error)))
        page.set_content('''<!doctype html><meta name="viewport" content="width=device-width, initial-scale=1">
          <section id="results" hidden><p id="result-meta"></p><pre id="preview"></pre>
          <nav id="downloads"></nav><pre id="result-warnings"></pre><div id="result-actions"></div>
          <section id="summary-result"></section><section id="highlights-result"></section></section>''')
        page.add_script_tag(content='''const $=id=>document.getElementById(id);let resultJob=null;
          let calls=[],nextRecord=null;async function readStatus(path){calls.push(path);return await nextRecord;}
          function openEditor(){}\n''' + source)
        def check(name, run_case):
            try:
                run_case()
                report["checks"].append({"name": name, "pass": True})
            except Exception as exc:
                report["checks"].append({"name": name, "pass": False, "error": str(exc)})
        def draw(record, supplied=False, extras=True):
            page.evaluate('''async ([job,record,supplied,extras])=>{calls=[];nextRecord=record;
              if(!extras)job.extras={};await showResults(job,false,supplied?record:null);}''',
                          [job, record, supplied, extras])
        def links():
            return page.locator("#downloads a").evaluate_all("els=>els.map(e=>e.getAttribute('href').split('/').pop())")
        def old_outputs():
            draw(before)
            assert page.locator("#preview").text_content() == job["preview"]
            assert {"summary_md", "highlights_md", "translation_el_txt"} <= set(links())
            assert "Old chapter" in page.locator("#summary-result").text_content()
            assert "Reader A" in page.locator("#highlights-result").text_content()
        def assert_after():
            expected = "Reader B: " + after["segments"][0]["text"]
            assert page.locator("#preview").text_content() == expected
            assert page.locator("#result-meta").text_content().startswith(after["title"] + " · en · local audio ai")
            assert set(links()) == {"txt", "srt", "vtt", "json", "zip"}
            assert page.locator("#summary-result").is_hidden() and page.locator("#highlights-result").is_hidden()
            assert page.evaluate("resultJob.title") == after["title"]
            assert not page.locator("#preview script").count() and not page.evaluate("Boolean(window.resultMarkupExecuted)")
        def edited():
            draw(after)
            assert_after()
            assert page.evaluate("calls.length") == 1
        def supplied():
            draw(after, supplied=True, extras=False)
            assert_after()
            assert page.evaluate("calls.length") == 0
        def changed_warning():
            record = {**after, "processing_metadata": {"warnings": ["New saved warning."]}}
            draw(record)
            assert "New saved warning." in page.locator("#result-warnings").text_content()
            assert "Review speaker labels." not in page.locator("#result-warnings").text_content()
            assert page.evaluate("resultJob.warnings") == ["New saved warning."]
        def wrong_identity():
            draw({**after, "id": "b" * 32})
            assert page.locator("#preview").text_content() == job["preview"]
            assert "Saved details unavailable" in page.locator("#result-actions").text_content()
        def race():
            page.evaluate('''async ([job,before,after])=>{calls=[];let release;
              nextRecord=new Promise(resolve=>{release=resolve;});const pending=showResults(job,false);
              await showResults({...job,extras:{}},false,after);release(before);await pending;}''',
                          [job, before, after])
            assert_after()
            assert page.evaluate("calls.length") == 1
        for name, case in (("unchanged_saved_outputs", old_outputs), ("real_committed_source_edit", edited),
                           ("supplied_record_no_extra_get", supplied), ("new_warning_projection", changed_warning),
                           ("invalid_detail_keeps_receipt", wrong_identity), ("older_read_cannot_replace_newer", race)):
            check(name, case)
        browser.close()
    report["pass"] = all(c["pass"] for c in report["checks"]) and not report["page_errors"]
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))
    return int(not report["pass"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--html", type=Path)
    parser.add_argument("--browser-executable")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    raise SystemExit(run(args.root, args.html or args.root / "static/index.html", args.browser_executable, args.output))
