"""Real Chromium regression: a pre-enhancement GET cannot erase acknowledged output."""
import os
import shutil
from pathlib import Path

import pytest

playwright = pytest.importorskip('playwright.sync_api')
HTML = Path(__file__).resolve().parents[1] / 'static/index.html'


@pytest.mark.parametrize('kind,scenario', [
    ('el', 'stale'), ('summary', 'stale'), ('highlights', 'stale'),
    ('el', 'null_revision'), ('el', 'stale_twice'), ('el', 'fresh'),
    ('el', 'other_record'),
])
def test_enhancement_open_race(kind, scenario):
    with playwright.sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium'), args=['--no-sandbox'])
        page = browser.new_page()
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.evaluate('''({kind,scenario}) => {
          const a='a'.repeat(32), b='b'.repeat(32);
          const record=id=>({id,title:id===a?'Target transcript':'Other transcript',language:'en',method:'asr',updated_at:1,
            segments:[{start:0,end:1,text:'Original words',speaker:''}],translations:{},summary:null,highlights:null,processing_metadata:{warnings:[]}});
          const enhanced=()=>{
            const result=record(a);result.updated_at=2;
            if(kind==='el')result.translations.el=[{start:0,end:1,text:'Αρχικές λέξεις',speaker:''}];
            if(kind==='summary')result.summary={summary:'A saved summary',key_points:['A point'],chapters:[{start:0,title:'Start'}]};
            if(kind==='highlights')result.highlights={source_segment_count:1,selected_segment_count:1,excerpts:[{start:0,end:1,text:'Original words',segment_indices:[0]}]};
            return result;
          };
          window.calls=[];window.hold=null;window.committed=false;
          window.fetch=async (url,options={})=>{
            const method=options.method||'GET';window.calls.push([url,method]);
            if(url.startsWith('/api/library?'))return Response.json({items:[b,a].map((id,i)=>({id,title:record(id).title,language:'en',preview:'Original words',created_at:2-i})),next_cursor:null});
            if(url==='/api/batches')return Response.json({items:[]});
            if(method==='POST'&&url.startsWith('/api/library/'+a+'/'))return new Promise(resolve=>{window.finishEnhancement=()=>{window.committed=true;resolve(Response.json(enhanced()));};});
            const id=url.split('/').pop();
            if(method==='GET'&&url.startsWith('/api/library/')){
              if(window.hold===id){window.hold=null;return new Promise(resolve=>{window.finishRead=()=>{
                const snapshot=scenario==='fresh'&&id===a?enhanced():record(id);
                if(scenario==='null_revision')snapshot.updated_at=null;
                resolve(Response.json(snapshot));
              };});}
              return Response.json(window.committed&&id===a&&scenario!=='stale_twice'?enhanced():record(id));
            }
            throw Error('unexpected request '+url);
          };
        }''', {'kind': kind, 'scenario': scenario})
        page.set_content(HTML.read_text(), wait_until='domcontentloaded')
        page.locator('#tab-library').click()
        target = page.locator('#library-items .library-item').filter(has_text='Target transcript').get_by_role('button', name='Open / edit')
        other = page.locator('#library-items .library-item').filter(has_text='Other transcript').get_by_role('button', name='Open / edit')
        title = page.locator('#edit-title')
        downloads = page.locator('#editor-downloads')
        expected = {'el': 'Greek TXT', 'summary': 'Summary MD', 'highlights': 'Highlights MD'}[kind]
        target.click()
        playwright.expect(title).to_have_value('Target transcript')
        page.locator('#editor-highlights' if kind == 'highlights' else '#editor-generate-'+kind).click()
        page.wait_for_function('typeof window.finishEnhancement==="function"')
        page.evaluate('(id)=>window.hold=id.repeat(32)', 'b' if scenario == 'other_record' else 'a')
        (other if scenario == 'other_record' else target).click()
        page.wait_for_function('typeof window.finishRead==="function"')
        page.evaluate('window.finishEnhancement()')
        playwright.expect(downloads).to_contain_text(expected)
        page.evaluate('window.finishRead()')
        # Allow the old GET body parser, possible retry, and render to settle.
        page.evaluate('()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))')
        if scenario == 'other_record':
            playwright.expect(title).to_have_value('Other transcript')
            playwright.expect(downloads).not_to_contain_text(expected)
        else:
            if scenario == 'stale_twice':
                playwright.expect(page.locator('#status-detail')).to_contain_text('The saved version has not arrived yet', timeout=2000)
            playwright.expect(title).to_have_value('Target transcript')
            playwright.expect(downloads).to_contain_text(expected, timeout=1500)
        expected_reads = 3 if scenario in ('stale', 'null_revision', 'stale_twice') else (1 if scenario == 'other_record' else 2)
        assert page.evaluate('window.calls.filter(([url,method])=>url.endsWith("a".repeat(32))&&method==="GET").length') == expected_reads
        assert page.evaluate('window.calls.filter(([,method])=>method==="POST").length') == 1
        assert not errors
        browser.close()
