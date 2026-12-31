"""Chromium: acknowledged deletion must not reopen an obsolete saved record."""
import os
import shutil
from pathlib import Path

import pytest

playwright = pytest.importorskip('playwright.sync_api')
HTML = Path(__file__).resolve().parents[1] / 'static/index.html'


@pytest.mark.parametrize('scenario', ['during_delete', 'earlier_read', 'other_pending', 'other_open', 'failed_delete'])
def test_delete_open_race(scenario):
    with playwright.sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium'), args=['--no-sandbox'])
        page = browser.new_page()
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.on('dialog', lambda dialog: dialog.accept())
        page.evaluate('''() => {
          const a='a'.repeat(32), b='b'.repeat(32);
          const record=id=>({id,title:id===a?'Target transcript':'Other transcript',language:'en',method:'asr',updated_at:1,
            segments:[{start:0,end:1,text:'Original words',speaker:''}],translations:{},summary:null,highlights:null,processing_metadata:{warnings:[]}});
          window.calls=[];window.hold=null;window.removed=false;
          window.fetch=async (url,options={})=>{
            const method=options.method||'GET';window.calls.push([url,method]);
            if(url.startsWith('/api/library?'))return Response.json({items:[b,a].filter(id=>id!==a||!window.removed).map((id,i)=>({id,title:record(id).title,language:'en',preview:'Original words',created_at:2-i})),next_cursor:null});
            if(url==='/api/batches')return Response.json({items:[]});
            const id=url.split('/').pop();
            if(url.startsWith('/api/library/')&&method==='DELETE')return new Promise(resolve=>{window.finishDelete=ok=>{window.removed=ok;resolve(Response.json(ok?{ok:true,id}:{detail:'Forbidden'},{status:ok?200:403}));};});
            if(url.startsWith('/api/library/')&&method==='GET'){
              if(window.hold===id)return new Promise(resolve=>{window.finishRead=()=>resolve(Response.json(record(id)));});
              return window.removed&&id===a?Response.json({detail:'Not found'},{status:404}):Response.json(record(id));
            }
            throw Error('unexpected request '+url);
          };
        }''')
        page.set_content(HTML.read_text(), wait_until='domcontentloaded')
        page.locator('#tab-library').click()
        target = page.locator('#library-items .library-item').filter(has_text='Target transcript').get_by_role('button', name='Open / edit')
        other = page.locator('#library-items .library-item').filter(has_text='Other transcript').get_by_role('button', name='Open / edit')
        title = page.locator('#edit-title')
        editor = page.locator('#editor')
        target.click()
        playwright.expect(title).to_have_value('Target transcript')
        if scenario in ('earlier_read', 'failed_delete'):
            page.evaluate('window.hold="a".repeat(32)')
            target.click()
            page.wait_for_function('typeof window.finishRead==="function"')
        page.locator('#editor-delete').click()
        page.wait_for_function('typeof window.finishDelete==="function"')
        if scenario == 'during_delete':
            target.click()
            # A pending deletion must not issue a second saved-record read.
            assert page.evaluate('window.calls.filter(([url,method])=>url.endsWith("a".repeat(32))&&method==="GET").length') == 1
        elif scenario in ('other_pending', 'other_open'):
            if scenario == 'other_pending':
                page.evaluate('window.hold="b".repeat(32)')
            other.click()
            if scenario == 'other_pending':
                page.wait_for_function('typeof window.finishRead==="function"')
            else:
                playwright.expect(title).to_have_value('Other transcript')
        page.evaluate('(ok)=>window.finishDelete(ok)', scenario != 'failed_delete')
        if scenario == 'failed_delete':
            playwright.expect(page.locator('#editor-message')).to_contain_text('Delete failed')
            page.evaluate('window.finishRead()')
            playwright.expect(editor).to_be_visible()
            playwright.expect(title).to_have_value('Target transcript')
        else:
            playwright.expect(page.locator('#library-items')).not_to_contain_text('Target transcript')
            if scenario != 'other_open':
                playwright.expect(editor).to_be_hidden(timeout=1500)
            if scenario in ('earlier_read', 'other_pending'):
                page.evaluate('window.finishRead()')
            if scenario in ('other_open', 'other_pending'):
                playwright.expect(editor).to_be_visible()
                playwright.expect(title).to_have_value('Other transcript')
            else:
                # Give the resolved stale promise and body parser a browser turn.
                page.evaluate('()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))')
                playwright.expect(editor).to_be_hidden(timeout=1500)
        assert page.evaluate('window.calls.filter(([,method])=>method==="DELETE").length') == 1
        assert not errors
        browser.close()
