"""Chromium document replacement with a controlled session-storage adapter/transport."""
import json
import os
from pathlib import Path

import pytest

KEY = "linkscribe.submission.v1"


@pytest.mark.parametrize("mode", ["link", "upload", "batch"])
@pytest.mark.parametrize("phase", ["pending", "accepted", "expired"])
def test_reload_submission(mode, phase):
    executable = os.environ.get("LINKSCRIBE_BROWSER_EXECUTABLE")
    if not executable:
        pytest.skip("Explicit Chromium executable required")
    from playwright import sync_api as pw

    html = Path(os.environ.get("LINKSCRIBE_SUBMISSION_SOURCE") or Path(__file__).resolve().parents[1] / "static/index.html").read_text(encoding="utf-8")
    config = json.dumps({"mode": mode, "phase": phase, "key": KEY})
    setup = """<script>(()=>{
      const config=CONFIG;
      const s=window.ownedSubmissionState??={value:null,posts:[],reads:[],after:false};
      Object.defineProperty(window,'sessionStorage',{configurable:true,value:{
        getItem:key=>{if(key!==config.key)throw Error('wrong storage key');return s.value;},
        setItem:(key,value)=>{if(key!==config.key)throw Error('wrong storage key');s.value=value;},
        removeItem:key=>{if(key!==config.key)throw Error('wrong storage key');s.value=null;}
      }});
      const reply=(data,status=200)=>new Response(JSON.stringify(data),{status,headers:{'Content-Type':'application/json'}});
      // This controlled bridge intercepts Fetch, not native XHR.
      window.XMLHttpRequest=undefined;
      window.fetch=async(path,options={})=>{
        if(options.method==='POST'){
          s.posts.push(path);
          s.key=options.headers['X-LinkScribe-Submission-Key'];
          if(!s.after&&config.phase==='pending')return new Promise(()=>{});
          if(s.after)return reply({detail:'Invalid owned media'},422);
          return reply({id:'owned-id'});
        }
        if(path.startsWith('/api/submissions/')){
          s.reads.push(path);
          return reply({detail:'Receipt not found'},404);
        }
        const expected=config.mode==='batch'?'/api/batches/owned-id':'/api/jobs/owned-id';
        if(path!==expected)throw Error('Unexpected request '+path);
        s.reads.push(path);
        if(!s.after)return new Promise(()=>{});
        if(config.phase==='expired')return reply({detail:'Job expired or not found'},404);
        if(config.mode==='batch')return reply({id:'owned-id',status:'done',stage:'Saved',total:1,completed:1,failed:0,jobs:[]});
        return reply({id:'owned-id',status:'done',stage:'Saved',title:'Owned recording',language:'en',method:'saved',segments:1,preview:'Owned transcript',extras:{}});
      };
    })();</script>""".replace("CONFIG", config)
    document = html.replace("<script>\n(() => {", setup+"<script>\n(() => {", 1)
    assert document != html

    def fill(page):
        page.locator(f"#tab-{mode}").click()
        if mode == "batch":
            page.locator("#batch-urls").fill("https://vimeo.com/123456789")
        elif mode == "upload":
            page.locator("#file").set_input_files({"name": "private-owned.wav", "mimeType": "audio/wav", "buffer": b"fixture"})
        else:
            page.locator("#url").fill("https://vimeo.com/123456789")
        page.locator("#consent").check()

    with pw.sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=executable, args=["--no-sandbox"])
        page = browser.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.set_content(document)
        fill(page)
        page.locator("#submit").click()
        page.wait_for_function("ownedSubmissionState.posts.length===1")
        if phase != "pending":
            page.wait_for_function("ownedSubmissionState.reads.length===1")
        key = page.evaluate("ownedSubmissionState.key")
        assert len(key) == 32 and all(ch in "0123456789abcdef" for ch in key)
        expected = {"state": "unconfirmed", "tab": mode, "key": key} if phase == "pending" else {"state": "accepted", "tab": mode, "id": "owned-id"}
        assert page.evaluate("JSON.parse(ownedSubmissionState.value)") == expected
        assert page.locator("#submit").is_disabled()
        # Execute a fresh production IIFE with the same storage adapter. This
        # does not claim to test the browser's real storage/navigation policy.
        page.evaluate("ownedSubmissionState.after=true")
        page.set_content(document)
        path = f"/api/{'batches' if mode == 'batch' else 'jobs'}/owned-id"
        if phase == "accepted":
            pw.expect(page.locator("#status-title")).to_have_text("Batch complete" if mode == "batch" else "Transcript created")
            assert page.evaluate("ownedSubmissionState.reads") == [path, path]
            assert page.evaluate("ownedSubmissionState.posts") == [f"/api/{mode}"]
            assert page.evaluate("ownedSubmissionState.value") is None
            assert page.locator("#submit").is_enabled()
            if mode == "batch":
                pw.expect(page.locator("#batch-download a")).to_have_attribute("href", "/api/batches/owned-id/download")
            else:
                pw.expect(page.locator("#preview")).to_have_text("Owned transcript")
        else:
            pw.expect(page.locator("#status-title")).to_have_text("Submission not confirmed" if phase == "pending" else "Status unavailable")
            assert page.evaluate("ownedSubmissionState.reads") == ([f"/api/submissions/{key}"] if phase == "pending" else [path, path])
            assert page.evaluate("JSON.parse(ownedSubmissionState.value)") == expected
            fill(page)
            page.once("dialog", lambda d: d.dismiss())
            page.locator("#submit").click()
            assert page.evaluate("ownedSubmissionState.posts") == [f"/api/{mode}"]
            page.once("dialog", lambda d: d.accept())
            page.locator("#submit").click()
            pw.expect(page.locator("#status-title")).to_have_text("Could not start")
            assert page.evaluate("ownedSubmissionState.posts") == [f"/api/{mode}"] * 2
            assert page.evaluate("JSON.parse(ownedSubmissionState.value)") == expected
        assert not errors
        browser.close()
