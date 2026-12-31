"""Real Chromium regression: saved batch history GET deadline and explicit retry."""
import os
import shutil
from pathlib import Path

import pytest

playwright = pytest.importorskip('playwright.sync_api')
HTML = Path(__file__).resolve().parents[1] / 'static/index.html'


@pytest.mark.parametrize('stall', ['headers', 'body'])
def test_saved_batch_history_deadline(stall):
    with playwright.sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium'), args=['--no-sandbox'])
        page = browser.new_page()
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.evaluate('''() => {
        window.historyCalls=[]; window.deadlines=[]; window.stall=null;
        const nativeTimeout=window.setTimeout.bind(window);
        window.setTimeout=(fn,ms,...args)=>{if(ms===15000){window.deadlines.push(ms);ms=250;}return nativeTimeout(fn,ms,...args);};
        window.fetch=async (url,options={})=>{
          if(url.startsWith('/api/library?'))return Response.json({items:[],next_cursor:null});
          window.historyCalls.push([url,options.method||'GET']);
          if(url!=='/api/batches')throw Error('unexpected request '+url);
          const signal=options.signal;
          const wait=()=>new Promise((resolve,reject)=>signal?.addEventListener('abort',()=>reject(signal.reason),{once:true}));
          if(window.stall==='headers')return wait();
          if(window.stall==='body')return new Response(new ReadableStream({start(c){c.enqueue(new TextEncoder().encode('{"items":'));signal?.addEventListener('abort',()=>c.error(signal.reason),{once:true});}}));
          return Response.json({items:[{id:'a'.repeat(32),status:'done',created_at:1,first_item:{title:window.titleForBatch||'Original batch',source:'sample.wav'},total:1,completed:1,failed:0,with_warnings:0}]});
        };
        }''')
        page.set_content(HTML.read_text(), wait_until="domcontentloaded")
        page.locator('#tab-library').click()
        playwright.expect(page.locator('#saved-batches')).to_contain_text('Original batch')
        page.evaluate('(stall)=>{window.stall=stall;window.deadlines=[];}', stall)
        # Reopening the tab always requests history, even on the parent.
        page.locator('#tab-library').click()
        playwright.expect(page.locator('#saved-batch-history-status')).to_contain_text('timed out', timeout=1500)
        playwright.expect(page.locator('#saved-batches')).to_contain_text('Original batch')
        assert page.evaluate('window.deadlines.includes(15000)')
        page.evaluate('window.stall=null;window.titleForBatch="Refreshed batch"')
        page.get_by_role('button', name='Refresh batches').click()
        playwright.expect(page.locator('#saved-batches')).to_contain_text('Refreshed batch')
        playwright.expect(page.locator('#saved-batch-history-status')).to_have_text('')
        assert page.evaluate('window.historyCalls.every(([url,method])=>url==="/api/batches"&&method==="GET")')
        assert len(page.evaluate('window.historyCalls')) == 3
        assert not errors
        browser.close()
