"""Real Chromium DOM check of the actual status renderer, no network/ASR."""
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
STAGES = [f"Recognizing speech locally... latest recognized timestamp: 00:00:{s} / 00:01:13 (not final)"
          for s in ("06", "27", "55")]


def test_unchanged_status_does_not_mutate_live_region():
    executable = os.environ.get("LINKSCRIBE_BROWSER_EXECUTABLE")
    if not executable:
        pytest.skip("Explicit Chromium executable required")
    from playwright.sync_api import sync_playwright

    html = (ROOT / "static/index.html").read_text(encoding="utf-8")
    # Use the actual production function, not a second implementation.
    start = html.index(" function showStatus(")
    end = html.index(" function setWorking(", start)
    renderer = html[start:end]
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=executable, args=["--no-sandbox"])
        try:
            page = browser.new_page(viewport={"width": 320, "height": 700})
            page.set_content('''<div id="status-box" class="status" role="status" aria-live="polite" hidden>
              <div><span id="status-spinner"></span><span id="status-title">Working...</span></div>
              <p id="status-detail"></p></div>''')
            page.evaluate("""() => {
              window.$ = id => document.getElementById(id);
              window.changes = {title: [], detail: []};
              for (const key of ['title','detail']) {
                const node = $('status-' + key);
                new MutationObserver(() => changes[key].push(node.textContent))
                  .observe(node, {childList:true, characterData:true, subtree:true});
              }
            }""")
            page.evaluate("() => {" + renderer + "; window.renderStatus = showStatus;}")
            for stage in STAGES:
                for _ in range(3):
                    # Each evaluation is a distinct event-loop turn, as with polls.
                    page.evaluate("stage => renderStatus('Processing your recording', stage)", stage)
                    assert page.locator("#status-detail").inner_text() == stage
            page.evaluate("() => renderStatus('Transcript created','Saved to your local library.',false,false)")
            assert page.locator("#status-spinner").is_hidden()
            assert page.locator("#status-title").inner_text() == "Transcript created"
            page.evaluate("() => renderStatus('Unable to transcribe','Controlled failure',true,false)")
            assert "error" in page.locator("#status-box").get_attribute("class")
            assert page.locator("#status-detail").inner_text() == "Controlled failure"
            changes = page.evaluate("window.changes")
            assert changes["detail"] == STAGES + ["Saved to your local library.", "Controlled failure"]
            assert changes["title"] == ["Processing your recording", "Transcript created", "Unable to transcribe"]
        finally:
            browser.close()
