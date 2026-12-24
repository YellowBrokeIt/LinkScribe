"""Chromium UI + real ASGI multipart, receipt DB and saved export regression.

The DOM/ASGI bridge deliberately does not test native browser network or
navigation. Worker dispatch is captured; owned deterministic text is saved.
"""
import os
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import app
import batch_store
import library


@pytest.mark.parametrize("mode", ["link", "upload", "batch"])
@pytest.mark.parametrize("lost_ack", [False, True])
def test_manual_reconnect(mode, lost_ack, monkeypatch, tmp_path):
    executable = os.environ.get("LINKSCRIBE_BROWSER_EXECUTABLE")
    if not executable:
        pytest.skip("Explicit Chromium executable required")
    from playwright import sync_api as pw

    monkeypatch.setattr(app, "DATA_DIR", tmp_path / "jobs")
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    monkeypatch.setattr(app, "jobs", {})
    monkeypatch.setattr(app, "batches", {})
    scheduled = []
    monkeypatch.setattr(app, "pool", SimpleNamespace(submit=lambda *args: scheduled.append(args)))
    posts, reads, identities, errors = [], [], [], []
    offline = True
    with TestClient(app.app) as client, pw.sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=executable, args=["--no-sandbox"])
        try:
            page = browser.new_page()
            page.set_default_timeout(5000)
            page.on("pageerror", lambda e: errors.append(str(e)))

            def bridge(_source, path, method, headers, fields):
                assert path.startswith("/api/")
                if method == "POST":
                    posts.append(path)
                    data, files = {}, {}
                    for entry in fields:
                        if len(entry) == 2:
                            data[entry[0]] = entry[1]
                        else:
                            name, filename, mime, content = entry
                            files[name] = (filename, bytes(content), mime)
                    response = client.post(path, headers=headers, data=data, files=files)
                    assert response.status_code == 200, response.text
                    identities.append(response.json()["id"])
                    if lost_ack:
                        return {"lost": True}
                else:
                    reads.append(path)
                    if offline and (path.startswith("/api/jobs/") or path.startswith("/api/batches/")
                                    or path.startswith("/api/submissions/")):
                        return {"status": 404, "body": '{"detail":"Temporary status loss"}'}
                    response = client.get(path, headers=headers)
                return {"status": response.status_code, "body": response.text}

            page.expose_binding("qaRequest", bridge)
            setup = """<script>
            window.qaReceipt=null;
            Object.defineProperty(window,'sessionStorage',{configurable:true,value:{
              getItem:()=>window.qaReceipt,
              setItem:(_,v)=>{window.qaReceipt=v;},
              removeItem:()=>{window.qaReceipt=null;}
            }});
            // This controlled bridge intercepts Fetch, not native XHR.
      window.XMLHttpRequest=undefined;
      window.fetch=async(path,options={})=>{
              const fields=[];
              if(options.body instanceof FormData){
                for(const [name,value] of options.body){
                  fields.push(typeof value==='string'?[name,value]:[name,value.name,value.type,Array.from(new Uint8Array(await value.arrayBuffer()))]);
                }
              }
              const result=await window.qaRequest(path,options.method||'GET',options.headers||{},fields);
              if(result.lost)throw new TypeError('Lost acknowledgement');
              return new Response(result.body,{status:result.status,headers:{'Content-Type':'application/json'}});
            };
            </script>"""
            html = client.get("/").text
            document = html.replace("<script>\n(() => {", setup+"<script>\n(() => {", 1)
            assert document != html
            page.set_content(document)
            page.locator(f"#tab-{mode}").click()
            if mode == "upload":
                page.locator("#file").set_input_files({"name": "owned.wav", "mimeType": "audio/wav", "buffer": b"owned media"})
            elif mode == "link":
                page.locator("#url").fill("https://vimeo.com/123456789")
            else:
                page.locator("#batch-urls").fill("https://vimeo.com/123456789\nhttps://vimeo.com/987654321")
            page.locator("#consent").check()
            page.locator("#submit").click()
            pw.expect(page.locator("#status-title")).to_have_text("Submission not confirmed" if lost_ack else "Status unavailable")
            pw.expect(page.locator("#submit")).to_be_enabled()
            identifier, = identities
            receipt = page.evaluate("JSON.parse(qaReceipt)")
            if lost_ack:
                assert receipt["state"] == "unconfirmed" and receipt["tab"] == mode
                assert library.get_submission(receipt["key"]) == {"kind": mode, "id": identifier}
            else:
                assert receipt == {"state": "accepted", "tab": mode, "id": identifier}
            assert len(scheduled) == 1
            if mode == "upload":
                assert (app.jobs[identifier].workdir / "input.wav").read_bytes() == b"owned media"
            # Finish owned fixture data; remove temporary jobs, as after restart.
            children = list(app.batches[identifier].job_ids) if mode == "batch" else [identifier]
            for child in children:
                job = app.jobs[child]
                library.save(child, job.source, job.title, "en", "audio_ai", [
                    {"start": 0., "end": 1., "text": "Owned recovered transcript", "speaker": "Reader"}
                ])
                if mode == "batch":
                    batch_store.mark_item(child, "done", library_id=child)
            if mode == "batch":
                batch_store.mark_batch(identifier, "done")
            app.jobs.clear()
            app.batches.clear()
            offline = False
            # The known-ID receipt must be just as reconnectable as an unknown one.
            button = page.locator("#recover-submission")
            pw.expect(button).to_be_visible(timeout=1000)
            button.click()
            pw.expect(page.locator("#status-title")).to_have_text("Batch complete" if mode == "batch" else "Saved transcript recovered")
            pw.expect(page.locator("#submit")).to_be_enabled()
            pw.expect(button).to_be_hidden()
            assert page.evaluate("qaReceipt") is None
            assert posts == [f"/api/{mode}"] and len(scheduled) == 1
            if mode == "batch":
                pw.expect(page.locator("#batch-progress")).to_contain_text("2/2 completed")
                assert client.get(f"/api/batches/{identifier}/download").status_code == 200
            else:
                pw.expect(page.locator("#preview")).to_contain_text("Reader: Owned recovered transcript")
                pw.expect(page.locator("#downloads a").first).to_have_attribute("href", f"/api/library/{identifier}/download/txt")
                assert "Owned recovered transcript" in client.get(f"/api/library/{identifier}/download/txt").text
            assert not errors, errors
        finally:
            browser.close()
