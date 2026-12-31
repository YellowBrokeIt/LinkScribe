"""Exercise the saved-library GET deadline with Chromium's real abort signals."""
import os
from pathlib import Path

import pytest


@pytest.mark.parametrize('stall', ['headers', 'body'])
@pytest.mark.parametrize('operation', ['initial', 'append', 'search'])
def test_library_deadline(stall, operation):
    executable = os.environ.get('LINKSCRIBE_BROWSER_EXECUTABLE')
    if not executable:
        pytest.skip('Explicit Chromium executable required')
    from playwright import sync_api as pw

    html = (Path(__file__).resolve().parents[1] / 'static/index.html').read_text(encoding='utf-8')
    setup = """<script>
    window.stall=null; window.requests=[]; window.aborted=0; window.timers=0;
    const realTimer=window.setTimeout.bind(window), realClear=window.clearTimeout.bind(window);
    const deadlines=new Set(); window.pendingDeadlines=()=>deadlines.size;
    window.setTimeout=(fn,ms,...args)=>{
      if(ms!==15000)return realTimer(fn,ms,...args);
      window.timers++;
      const id=realTimer(()=>{deadlines.delete(id);fn(...args);},250);
      deadlines.add(id);return id;
    };
    window.clearTimeout=id=>{deadlines.delete(id);realClear(id);};
    const row=(n,title)=>({id:String(n).padStart(32,'0'),title,language:'el',preview:'Ελληνικά',created_at:10});
    const first=row(2,'First transcript'), second=row(1,'Second transcript');
    const reply=data=>new Response(JSON.stringify(data),{headers:{'Content-Type':'application/json'}});
    window.fetch=async(path,options={})=>{
      window.requests.push({path,method:options.method||'GET'});
      if(path==='/api/batches')return reply({items:[]});
      if(!path.startsWith('/api/library?'))throw Error('Unexpected request '+path);
      const mode=window.stall; window.stall=null;
      const abort=fn=>options.signal?.addEventListener('abort',()=>{window.aborted++;fn(options.signal.reason);},{once:true});
      if(mode==='headers')return new Promise((resolve,reject)=>abort(reject));
      if(mode==='body')return new Response(new ReadableStream({start(controller){
        controller.enqueue(new TextEncoder().encode('{"items":'));abort(reason=>controller.error(reason));
      }}),{headers:{'Content-Type':'application/json'}});
      const params=new URLSearchParams(path.split('?')[1]);
      if(params.has('before_id')||params.get('q')==='new')return reply({items:[second],next_cursor:null});
      return reply({items:[first],next_cursor:{id:first.id,created_at:first.created_at}});
    };
    </script>"""
    with pw.sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=executable, args=['--no-sandbox'])
        page = browser.new_page()
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.set_content(html.replace('<script>\n(() => {', setup+'<script>\n(() => {', 1))
        if operation == 'initial':
            page.evaluate('mode=>window.stall=mode', stall)
        page.locator('#tab-library').click()
        more = page.locator('#library-more')
        rows = page.locator('#library-items .library-item')
        feedback = page.locator('#library-page-message')
        if operation != 'initial':
            pw.expect(rows).to_have_count(1)
            pw.expect(more).to_be_enabled()
            page.evaluate('mode=>window.stall=mode', stall)
            if operation == 'append':
                more.click()
            else:
                page.locator('#library-search').fill('new')
                page.locator('#library-refresh').click()
        message = page.locator('#library-items') if operation == 'initial' else feedback
        pw.expect(message).to_contain_text('Status check timed out', timeout=2500)
        pw.expect(more).to_be_enabled()
        assert page.evaluate('[window.aborted,window.pendingDeadlines()]') == [1, 0]
        if operation == 'initial':
            pw.expect(rows).to_have_count(0)
            page.locator('#library-refresh').click()
            pw.expect(rows).to_have_count(1)
        else:
            pw.expect(rows).to_have_count(1)
            pw.expect(rows.first).to_contain_text('First transcript')
            pw.expect(feedback).to_contain_text('outdated')
            if operation == 'append':
                pw.expect(more).to_be_visible()
                more.click()
                pw.expect(rows).to_have_count(2)
            else:
                pw.expect(more).to_be_hidden()
                page.locator('#library-refresh').click()
                pw.expect(rows).to_have_count(1)
                pw.expect(rows.first).to_contain_text('Second transcript')
        pw.expect(feedback).to_have_text('')
        requests = page.evaluate('window.requests')
        assert all(req['method'] == 'GET' for req in requests)
        assert sum(req['path'] == '/api/batches' for req in requests) == 1
        requests = [req for req in requests if req['path'].startswith('/api/library?')]
        assert len(requests) == (2 if operation == 'initial' else 3)
        assert page.evaluate('[window.timers,window.pendingDeadlines()]') == [len(requests), 0]
        if operation == 'append':
            assert requests[1]['path'] == requests[2]['path']
            assert 'before_id=' in requests[2]['path']
        if operation == 'search':
            assert requests[1]['path'] == requests[2]['path'] == '/api/library?q=new'
        assert not errors
        browser.close()
