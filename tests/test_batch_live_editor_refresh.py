"""Chromium DOM + loopback API regression for terminal batch views after edits.

Uses the controlled boundary server from test_process_restart_workflow; this
exercises Chromium DOM, Python loopback HTTP, the app and SQLite. Browser HTTP
and model accuracy are not tested.
"""
import os
import shutil

import pytest
from test_process_restart_workflow import (
    FIRST, LEGACY, LEGACY_BATCH, NOTE, legacy_archive, post, get, server,
)


@pytest.mark.skipif(not os.environ.get("LINKSCRIBE_BROWSER_EXECUTABLE"),
                    reason="Explicit Chromium executable required")
def test_terminal_batch_refreshes_after_editor_mutations(tmp_path, monkeypatch):
    from playwright import sync_api as pw
    import batch_store
    import library

    executable = os.environ["LINKSCRIBE_BROWSER_EXECUTABLE"]
    assert shutil.which(executable)
    directory = tmp_path / "source"
    directory.mkdir()
    monkeypatch.setattr(library, "DB_FILE", directory / "library.sqlite3")
    with server(directory, 1) as (client, _):
        post(client, "/api/library/restore", files={"file": ("legacy.zip", legacy_archive())})
    batch_store.create(LEGACY_BATCH, [{"id": LEGACY, "source": FIRST, "title": "Legacy transcript"}], {})
    batch_store.mark_item(LEGACY, "done", library_id=LEGACY)
    batch_store.mark_batch(LEGACY_BATCH, "done")
    with server(directory, 2) as (client, _), pw.sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=executable, args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.set_default_timeout(5000)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("dialog", lambda dialog: dialog.accept())
        try:
            # Test DOM independently of browser networking; the bridge uses
            # the real server over Python HTTP, not synthetic response data.
            def bridge(_source, path, method, headers, body):
                assert path.startswith("/api/")
                response = client.request(method, path, headers=headers, content=body)
                return {"status": response.status_code, "body": response.text}
            page.expose_binding("qaRequest", bridge)
            setup = """<script>
            window.fetch = async (path, options={}) => {
              const result = await window.qaRequest(path, options.method || 'GET',
                {...options.headers}, options.body || null);
              return new Response(result.body, {status: result.status, headers: {'Content-Type':'application/json'}});
            };
            </script>"""
            html = get(client, "/").text
            page.set_content(html.replace("<script>\n(() => {", setup + "<script>\n(() => {", 1))
            page.locator("#tab-library").click()
            history = page.locator("#saved-batches .batch-item").filter(has_text="Legacy transcript")
            history.get_by_role("button", name="View").click()
            progress = page.locator("#batch-progress")
            row = page.locator("#batch-list .batch-item")
            pw.expect(progress).to_contain_text("1 completed with warnings")
            pw.expect(row).to_contain_text(NOTE)
            row.get_by_role("button", name="Open", exact=True).click()
            page.locator("#edit-title").fill("Corrected meeting")
            page.get_by_label("Text of segment 1", exact=True).fill("Original speech")
            page.locator("#editor-save").click()
            pw.expect(page.locator("#editor-message")).to_contain_text("Saved.")
            assert get(client, f"/api/batches/{LEGACY_BATCH}").json()["with_warnings"] == 0
            pw.expect(progress).to_contain_text("0 completed with warnings")
            pw.expect(row).to_contain_text("Corrected meeting")
            pw.expect(row).not_to_contain_text(NOTE)
            pw.expect(page.locator("#saved-batches")).to_contain_text("Corrected meeting")
            pw.expect(page.locator("#saved-batches")).to_contain_text("0 completed with warnings")
            page.locator("#editor-delete").click()
            pw.expect(page.locator("#editor")).to_be_hidden()
            pw.expect(progress).to_contain_text("1 failed")
            pw.expect(row.get_by_role("button", name="Open", exact=True)).to_have_count(0)
            pw.expect(row).to_contain_text(batch_store.REMOVED_ERROR)
            assert get(client, f"/api/batches/{LEGACY_BATCH}").json()["failed_sources"] == []
            assert not errors, errors
        finally:
            browser.close()
