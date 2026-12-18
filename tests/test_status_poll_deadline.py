"""Chromium status deadline regression with controlled fetch and native abort signals."""
import os
from pathlib import Path

import pytest


@pytest.mark.parametrize("mode", ["link", "batch", "upload"])
@pytest.mark.parametrize("stalls", [["headers"], ["body"], ["headers", "body", "headers"]], ids=["headers", "body", "exhausted"])
def test_status_deadline(mode, stalls):
    executable = os.environ.get("LINKSCRIBE_BROWSER_EXECUTABLE")
    if not executable:
        pytest.skip("Explicit Chromium executable required")
    from playwright import sync_api as pw

    html = (Path(__file__).resolve().parents[1] / "static/index.html").read_text(encoding="utf-8")
    setup = """<script>
    window.statusReads=0; window.submissions=[]; window.stalls=[]; window.aborted=0; window.deadlineTimers=0; window.uploadAcks=0;
    const realTimer=window.setTimeout.bind(window), realClear=window.clearTimeout.bind(window);
    const deadlines=new Set(); window.pendingDeadlines=()=>deadlines.size;
    window.setTimeout=(fn,ms,...args)=>{
      if(ms!==15000)return realTimer(fn,ms,...args);
      window.deadlineTimers++; const id=realTimer(()=>{deadlines.delete(id);fn(...args);},250);
      deadlines.add(id);return id;
    };
    window.clearTimeout=id=>{deadlines.delete(id);realClear(id);};
    const reply=data=>new Response(JSON.stringify(data),{headers:{'Content-Type':'application/json'}});
    // Upload uses XMLHttpRequest in production. Keep the acknowledgement
    // controlled here, but exercise the actual upload adapter and its events.
    window.XMLHttpRequest=class extends EventTarget {
      constructor(){super();this.upload=new EventTarget();this.readyState=0;this.status=0;this.headers={};}
      open(method,path){if(method!=='POST'||path!=='/api/upload')throw Error('Unexpected XHR');this.path=path;this.readyState=1;}
      setRequestHeader(name,value){this.headers[name]=value;}
      send(body){
        if(!(body instanceof FormData)||!(body.get('file') instanceof File)||!this.headers['X-LinkScribe-Submission-Key'])throw Error('Invalid upload');
        window.submissions.push(this.path);
        realTimer(()=>{
          this.upload.dispatchEvent(new ProgressEvent('progress',{loaded:7,total:7,lengthComputable:true}));
          this.upload.dispatchEvent(new ProgressEvent('load'));
          this.readyState=2;this.status=200;this.dispatchEvent(new Event('readystatechange'));
          this.readyState=4;this.responseText=JSON.stringify({id:'active'});window.uploadAcks++;
          this.dispatchEvent(new Event('readystatechange'));this.dispatchEvent(new Event('load'));
        },0);
      }
      abort(){this.dispatchEvent(new Event('abort'));}
    };
    window.fetch=async(path,options={})=>{
      if(options.method==='POST'){
        window.submissions.push(path);return reply({id:'active'});
      }
      if(path!='/api/jobs/active'&&path!='/api/batches/active')throw Error('Unexpected request '+path);
      const stall=window.stalls[window.statusReads++];
      const abort=fn=>options.signal?.addEventListener('abort',()=>{window.aborted++;fn(options.signal.reason);},{once:true});
      if(stall==='headers')return new Promise((resolve,reject)=>abort(reject));
      if(stall==='body')return new Response(new ReadableStream({start(controller){
        controller.enqueue(new TextEncoder().encode('{"status":'));abort(reason=>controller.error(reason));
      }}),{headers:{'Content-Type':'application/json'}});
      const job={id:'active',status:'done',stage:'Saved',title:'Owned recording',language:'en',method:'saved',segments:1,preview:'Owned transcript',extras:{}};
      return reply(path.includes('/batches/')?{id:'active',status:'done',stage:'Saved',total:1,completed:1,failed:0,jobs:[]}:job);
    };
    </script>"""
    with pw.sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=executable, args=["--no-sandbox"])
        page = browser.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.set_content(html.replace("<script>\n(() => {", setup+"<script>\n(() => {", 1))
        page.evaluate("stalls=>window.stalls=stalls", stalls)
        if mode == "batch":
            page.locator("#tab-batch").click()
            page.locator("#batch-urls").fill("https://vimeo.com/123456789")
        elif mode == "upload":
            page.locator("#tab-upload").click()
            page.locator("#file").set_input_files({"name": "owned.wav", "mimeType": "audio/wav", "buffer": b"fixture"})
        else:
            page.locator("#url").fill("https://vimeo.com/123456789")
        page.locator("#consent").check()
        page.locator("#submit").click()
        pw.expect(page.locator("#status-title")).to_have_text("Reconnecting to status", timeout=3000)
        pw.expect(page.locator("#submit")).to_be_disabled()
        exhausted = len(stalls) == 3
        expected = "Status unavailable" if exhausted else ("Batch complete" if mode == "batch" else "Transcript created")
        pw.expect(page.locator("#status-title")).to_have_text(expected, timeout=8000)
        pw.expect(page.locator("#submit")).to_be_enabled()
        if exhausted:
            pw.expect(page.locator("#status-detail")).to_contain_text("Status check timed out")
            pw.expect(page.locator("#status-detail")).to_contain_text("may still be processing")
            page.wait_for_timeout(1800)
        elif mode == "batch":
            pw.expect(page.locator("#batch-download a")).to_have_attribute("href", "/api/batches/active/download")
        else:
            pw.expect(page.locator("#preview")).to_have_text("Owned transcript")
        reads = 3 if exhausted else 2
        assert page.evaluate("window.submissions") == [f"/api/{mode}"]
        assert page.evaluate("window.uploadAcks") == (1 if mode == "upload" else 0)
        # The submission itself also has a 15-second acknowledgement deadline.
        # All status deadlines and that additional timer must be cleared.
        assert page.evaluate("[window.statusReads,window.aborted,window.deadlineTimers,window.pendingDeadlines()]") == [reads,len(stalls),reads+1,0]
        assert not errors
        browser.close()
