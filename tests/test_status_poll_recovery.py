"""Chromium status GET recovery; controlled transport, not real transcription."""
import os
from pathlib import Path

import pytest


@pytest.fixture
def status_page():
    executable = os.environ.get("LINKSCRIBE_BROWSER_EXECUTABLE")
    if not executable:
        pytest.skip("Explicit Chromium executable required")
    from playwright import sync_api as pw
    html = (Path(__file__).resolve().parents[1] / "static/index.html").read_text(encoding="utf-8")
    setup = """<script>
    window.statusReads=0; window.submissions=0; window.responses=[];
    const reply=(data,status=200)=>new Response(JSON.stringify(data),{status,headers:{'Content-Type':'application/json'}});
    window.fetch=async(path,options={})=>{
      if(options.method==='POST'){
        if(path!='/api/link' && path!='/api/batch')throw Error('Unexpected submission '+path);
        window.submissions++; return reply({id:'active'});
      }
      if(path==='/api/jobs/active'||path==='/api/batches/active'){
        window.statusReads++;
        const next=window.responses.shift();
        if(next==='network')throw new TypeError('Network unavailable');
        if(typeof next==='number')return reply({detail:'Status endpoint unavailable'},next);
        if(!next)throw Error('Unexpected extra status read');
        const job={id:'active',status:next,stage:'Owned recording',title:'Owned recording',language:'en',method:'saved',segments:1,preview:'Owned transcript',extras:{}};
        return reply(path.includes('/batches/')?{id:'active',status:next,stage:'Owned batch',total:1,completed:next==='done'?1:0,failed:0,jobs:[]}:job);
      }
      if(path.startsWith('/api/library?')||path==='/api/batches')return reply({items:[]});
      throw Error('Unexpected request '+path);
    };
    </script>"""
    with pw.sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=executable, args=["--no-sandbox"])
        page = browser.new_page()
        page.set_default_timeout(10000)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.set_content(html.replace("<script>\n(() => {", setup+"<script>\n(() => {", 1))
        yield page, pw
        assert not errors, errors
        browser.close()


def start(page, mode, responses):
    page.evaluate("responses=>window.responses=responses", responses)
    if mode == "batch":
        page.locator("#tab-batch").click()
        page.locator("#batch-urls").fill("https://vimeo.com/123456789")
    else:
        page.locator("#url").fill("https://vimeo.com/123456789")
    page.locator("#consent").check()
    page.locator("#submit").click()


@pytest.mark.parametrize("mode", ["link", "batch"])
def test_transient_status_get_recovers_without_resubmitting(status_page, mode):
    page, pw = status_page
    start(page, mode, ["network", 503, "done"])
    pw.expect(page.locator("#status-title")).to_have_text("Reconnecting to status")
    pw.expect(page.locator("#submit")).to_be_disabled()
    pw.expect(page.locator("#status-title")).to_have_text("Batch complete" if mode == "batch" else "Transcript created")
    pw.expect(page.locator("#submit")).to_be_enabled()
    assert page.evaluate("[window.submissions, window.statusReads]") == [1, 3]
    if mode == "batch":
        pw.expect(page.locator("#batch-download a")).to_have_attribute("href", "/api/batches/active/download")
    else:
        pw.expect(page.locator("#preview")).to_have_text("Owned transcript")


@pytest.mark.parametrize("mode", ["link", "batch"])
def test_successful_status_read_resets_consecutive_failure_budget(status_page, mode):
    page, pw = status_page
    start(page, mode, [503, "working", 503, "network", "done"])
    pw.expect(page.locator("#status-title")).to_have_text("Batch complete" if mode == "batch" else "Transcript created", timeout=12000)
    assert page.evaluate("[window.submissions, window.statusReads]") == [1, 5]


@pytest.mark.parametrize("mode", ["link", "batch"])
@pytest.mark.parametrize("responses,reads", [([404], 1), (["network", 503, 502], 3)])
def test_unavailable_status_reports_uncertainty_and_stops_retrying(status_page, mode, responses, reads):
    page, pw = status_page
    start(page, mode, responses)
    pw.expect(page.locator("#status-title")).to_have_text("Status unavailable")
    pw.expect(page.locator("#status-detail")).to_contain_text("may still be processing")
    pw.expect(page.locator("#status-detail")).to_contain_text("before starting again")
    pw.expect(page.locator("#submit")).to_be_enabled()
    assert page.evaluate("[window.submissions, window.statusReads]") == [1, reads]
    page.wait_for_timeout(1800)
    assert page.evaluate("[window.submissions, window.statusReads]") == [1, reads]
