"""Chromium: acknowledged library deletion fences stale batch actions."""
import os
from pathlib import Path

import pytest

BATCH = "a" * 32
ID = "b" * 32
SIBLING = "c" * 32
SOURCE = "https://vimeo.com/12345678"
OTHER = "https://vimeo.com/12345679"


@pytest.mark.parametrize("failure", ["http", "invalid", "success"])
def test_batch_actions_wait_for_fresh_receipt(failure):
    executable = os.environ.get("LINKSCRIBE_BROWSER_EXECUTABLE")
    if not executable:
        pytest.skip("Explicit Chromium executable required")
    from playwright import sync_api as pw

    html = (Path(__file__).resolve().parents[1] / "static/index.html").read_text(encoding="utf-8")
    setup = """<script>
    const bid='a'.repeat(32), id='b'.repeat(32), sibling='c'.repeat(32);
    const source='https://vimeo.com/12345678', other='https://vimeo.com/12345679';
    const json=(data,status=200)=>new Response(JSON.stringify(data),{status,headers:{'Content-Type':'application/json'}});
    const record={id,title:'Owned Greek record',language:'el',method:'local_audio_ai',updated_at:1,
      segments:[{start:0,end:1,text:'Καλημέρα.'}],translations:{},summary:null,highlights:null};
    window.deleted=false;window.pending=[];window.calls=[];
    function detail(){return {id:bid,status:'done',stage:'Complete',total:2,completed:2,failed:window.deleted?2:1,with_warnings:0,
      jobs:[{id,title:record.title,source,status:window.deleted?'error':'done',stage:'Saved',error:window.deleted?'Transcript was removed from the library after processing.':'',warnings:[],library_id:window.deleted?'':id},
      {id:sibling,title:'Unavailable provider',source:other,status:'error',stage:'Failed',error:'Provider failure',warnings:[],library_id:''}],failed_sources:[other]};}
    window.fetch=async(path,options={})=>{
      window.calls.push([path,options.method||'GET']);
      if(path.startsWith('/api/library?'))return json({items:[],next_cursor:null});
      if(path==='/api/batches')return json({items:[{id:bid,status:'done',created_at:1,first_item:{title:record.title,source},total:2,completed:2,failed:window.deleted?2:1,with_warnings:0}]});
      if(path==='/api/library/'+id){if(options.method==='DELETE'){window.deleted=true;return json({ok:true});}return json(record);}
      if(path==='/api/batches/'+bid){if(window.deleted)return new Promise(resolve=>window.pending.push(resolve));return json(detail());}
      throw Error('Unexpected request '+path);
    };
    window.reply=kind=>window.pending.shift()(kind==='http'?json({detail:'Offline'},503):kind==='invalid'?json({id:bid}):json(detail()));
    </script>"""
    with pw.sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=executable, args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.set_default_timeout(5000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("dialog", lambda d: d.accept())
        try:
            page.set_content(html.replace("<script>\n(() => {", setup+"<script>\n(() => {", 1))
            page.locator("#tab-library").click()
            page.locator("#saved-batches").get_by_role("button", name="View").click()
            opened = page.locator("#batch-list").get_by_role("button", name="Open", exact=True)
            retry = page.locator("#batch-download").get_by_role("button", name="Prepare failed links for a new batch")
            pw.expect(opened).to_be_enabled()
            pw.expect(retry).to_be_enabled()
            opened.click()
            pw.expect(page.locator("#editor")).to_be_visible()
            page.locator("#editor-delete").click()
            page.wait_for_function("window.pending.length === 1")
            pw.expect(page.locator("#editor")).to_be_hidden()
            pw.expect(page.locator("#batch-refresh-status")).to_contain_text("Refreshing saved batch")
            # Immediate action fence, while the authoritative read is pending.
            assert opened.is_disabled() and retry.is_disabled()
            page.evaluate("kind=>window.reply(kind)", failure)
            if failure != "success":
                pw.expect(page.locator("#batch-refresh-status")).to_contain_text("outdated")
                assert opened.is_disabled() and retry.is_disabled()
                page.locator("#saved-batches").get_by_role("button", name="View").click()
                page.wait_for_function("window.pending.length === 1")
                page.evaluate("window.reply('success')")
            pw.expect(page.locator("#batch-progress")).to_contain_text("2 failed")
            pw.expect(opened).to_have_count(0)
            pw.expect(retry).to_be_enabled()
            pw.expect(page.locator("#batch-list")).to_contain_text("Transcript was removed")
            retry.click()
            pw.expect(page.locator("#batch-urls")).to_have_value(OTHER)
            pw.expect(page.locator("#consent")).not_to_be_checked()
            assert not page.evaluate("window.calls.some(([path,method])=>method==='POST')")
            assert not errors, errors
        finally:
            browser.close()
