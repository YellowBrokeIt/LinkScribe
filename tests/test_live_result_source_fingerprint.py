"""Real Chromium/HTTP regression; provider and native model boundaries are controlled."""
import os
import re
import sqlite3
from urllib.parse import urlsplit

import pytest

from test_process_restart_workflow import FIRST, server


@pytest.mark.parametrize("replace_during_hydration", [True, False])
def test_live_result_cannot_open_an_unrelated_restored_record(tmp_path, replace_during_hydration):
    executable = os.environ.get("LINKSCRIBE_BROWSER_EXECUTABLE")
    if not executable:
        pytest.skip("Explicit Chromium executable required")
    from playwright import sync_api as pw

    directory = tmp_path / "source"
    with server(directory, 1) as (client, _pid), pw.sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=executable, args=["--no-sandbox"])
        try:
            page = browser.new_page()
            page.set_default_timeout(10000)
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            replacement = "https://vimeo.com/987654321"
            changed = []

            def replace_record(identifier):
                with sqlite3.connect(directory / "library.sqlite3") as connection:
                    cursor = connection.execute("UPDATE transcripts SET source=?, title=? WHERE id=?",
                                                (replacement, "Different Greek recording", identifier))
                    assert cursor.rowcount == 1
                changed.append(identifier)

            def bridge(_source, path, method, headers, fields):
                assert path.startswith("/api/")
                match = re.fullmatch(r"/api/library/([a-f0-9]{32})", urlsplit(path).path)
                if replace_during_hydration and method == "GET" and match and not changed:
                    replace_record(match[1])
                response = client.request(method, path, headers=headers,
                                          data=dict(fields) if fields else None)
                return {"status": response.status_code, "body": response.text}

            # Chromium navigation to loopback is administrator-blocked in the
            # available runner. Exercise the actual DOM and real HTTP server
            # through a deliberately explicit test transport, not browser networking.
            page.expose_binding("qaRequest", bridge)
            setup = """<script>
            window.qaReceipt=null;
            Object.defineProperty(window,'sessionStorage',{configurable:true,value:{
              getItem:()=>window.qaReceipt,setItem:(_,v)=>{window.qaReceipt=v;},
              removeItem:()=>{window.qaReceipt=null;}
            }});
            window.XMLHttpRequest=undefined;
            window.fetch=async(path,options={})=>{
              const fields=options.body instanceof FormData?[...options.body]:[];
              const result=await window.qaRequest(path,options.method||'GET',options.headers||{},fields);
              return new Response(result.body,{status:result.status,headers:{'Content-Type':'application/json'}});
            };
            </script>"""
            html=client.get("/").text
            document=html.replace("<script>\n(() => {",setup+"<script>\n(() => {",1)
            assert document!=html
            page.route("**/*",lambda route:route.abort())
            page.set_content(document,wait_until="domcontentloaded")
            page.locator("#url").fill(FIRST)
            page.locator("#mode").select_option("captions")
            page.locator("#highlights").check()
            page.locator("#consent").check()
            page.locator("#submit").click()
            pw.expect(page.locator("#submit")).to_be_enabled(timeout=15000)
            if replace_during_hydration:
                assert len(changed) == 1
                identifier = changed[0]
                pw.expect(page.locator("#status-title")).to_have_text("Saved source unavailable")
                pw.expect(page.locator("#results")).to_be_hidden()
                assert page.locator("#downloads a").count() == 0
            else:
                pw.expect(page.locator("#results")).to_be_visible()
                pw.expect(page.locator("#preview")).to_contain_text("approved limit is 90 euros")
                href = page.locator("#downloads a").first.get_attribute("href")
                identifier = urlsplit(href).path.split("/")[3]
                assert client.get(href).status_code == 200
                replace_record(identifier)
                # The actual link must not silently download a replacement row.
                response = client.get(href)
                assert response.status_code == 409, response.text
                page.get_by_role("button", name="Open in library / edit").click()
                pw.expect(page.locator("#status-title")).to_have_text("Cannot open transcript")
                pw.expect(page.locator("#editor")).to_be_hidden()
            # The restored record is still accessible from the independent library.
            assert client.get(f"/api/library/{identifier}").json()["source"] == replacement
            assert client.get(f"/api/library/{identifier}/download/txt").status_code == 200
            page.locator("#tab-library").click()
            page.locator("#library-search").fill("Different Greek recording")
            page.locator("#library-refresh").click()
            page.get_by_role("button", name="Open / edit").click()
            pw.expect(page.locator("#edit-title")).to_have_value("Different Greek recording")
            assert not errors, errors
        finally:
            browser.close()
