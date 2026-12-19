"""A new valid submission retires the previous result, not its saved record."""

import library
from test_bilingual_saved_exports import bilingual, browser_page


def open_previous_result(page, pw, identifier):
    # Only admission of media is controlled; status, records, highlights and
    # editing go through the application's real API and SQLite store.
    page.evaluate('''id => {
      const original=window.fetch;
      const json=data=>new Response(JSON.stringify(data), {headers:{'Content-Type':'application/json'}});
      window.fetch=async (path,options={})=>{
        if(path==='/api/link' && options.method==='POST') return json({id});
        if(path==='/api/batch' && options.method==='POST'){
          return new Promise(resolve=>window.finishBatchAdmission=()=>resolve(json({id:'new-batch'})));
        }
        if(path==='/api/batches/new-batch') return json({id:'new-batch',status:'done',stage:'New batch finished',completed:1,total:1,failed:0,jobs:[]});
        return original(path,options);
      };
    }''', identifier)
    page.locator('#tab-link').click()
    page.locator('#url').fill('https://vimeo.com/123456789')
    page.locator('#consent').check()
    page.locator('#submit').click()
    pw.expect(page.locator('#results')).to_be_visible()
    pw.expect(page.locator('#submit')).to_be_enabled()
    page.locator('#result-actions').get_by_role('button',name='Open in library / edit').click()
    pw.expect(page.locator('#edit-title')).to_have_value('Bilingual record')


def start_new_batch(page, pw):
    page.locator('#tab-batch').click()
    page.locator('#batch-urls').fill('https://vimeo.com/123456789')
    page.locator('#consent').check()
    page.locator('#submit').click()
    page.wait_for_function("typeof window.finishBatchAdmission === 'function'")
    pw.expect(page.locator('#results')).to_be_hidden()
    pw.expect(page.locator('#submit')).to_be_disabled()


def finish_new_batch(page, pw):
    page.evaluate('window.finishBatchAdmission()')
    pw.expect(page.locator('#batch-progress')).to_contain_text('New batch finished')
    pw.expect(page.locator('#batch-download a')).to_have_attribute('href','/api/batches/new-batch/download')
    pw.expect(page.locator('#results')).to_be_hidden()
    pw.expect(page.locator('#submit')).to_be_enabled()


def test_old_highlight_receipt_does_not_reopen_result(bilingual, browser_page):
    job, _, _ = bilingual
    _, page, pw = browser_page
    open_previous_result(page, pw, job.id)
    page.evaluate('''id=>{
      const original=window.fetch;
      window.fetch=async (path,options={})=>{
        const response=await original(path,options);
        if(path.startsWith('/api/library/'+id+'/highlights?') && options.method==='POST'){
          await new Promise(resolve=>window.releaseHighlights=resolve);
        }
        return response;
      };
    }''', job.id)
    page.locator('#editor-highlights').click()
    page.wait_for_function("typeof window.releaseHighlights === 'function'")
    committed = library.get(job.id)
    assert committed['highlights']
    start_new_batch(page,pw)
    page.evaluate('window.releaseHighlights()')
    pw.expect(page.locator('#editor-save')).to_be_enabled()
    pw.expect(page.locator('#editor-highlights-result')).to_be_visible()
    assert library.get(job.id)==committed
    finish_new_batch(page,pw)


def test_inflight_old_result_refresh_does_not_reopen_result(bilingual, browser_page):
    job, _, outputs = bilingual
    _, page, pw = browser_page
    open_previous_result(page,pw,job.id)
    page.evaluate('''id=>{
      const original=window.fetch;
      let confirmed=false,reads=0;
      window.fetch=async (path,options={})=>{
        const response=await original(path,options);
        if(path==='/api/library/'+id){
          if(options.method==='PUT') confirmed=true;
          else if(confirmed && ++reads===2) await new Promise(resolve=>window.releaseResultRefresh=resolve);
        }
        return response;
      };
    }''',job.id)
    page.locator('#edit-title').fill('Renamed while refreshing')
    page.locator('#editor-save').click()
    page.wait_for_function("typeof window.releaseResultRefresh === 'function'")
    committed=library.get(job.id)
    assert committed['title']=='Renamed while refreshing' and committed['translations']==outputs
    start_new_batch(page,pw)
    page.evaluate('window.releaseResultRefresh()')
    pw.expect(page.locator('#editor-message')).to_contain_text('Saved. Existing translations')
    assert library.get(job.id)==committed
    finish_new_batch(page,pw)


def test_current_result_still_refreshes_after_highlights(bilingual, browser_page):
    job, _, _ = bilingual
    _,page,pw=browser_page
    open_previous_result(page,pw,job.id)
    page.locator('#editor-highlights').click()
    pw.expect(page.locator('#editor-save')).to_be_enabled()
    pw.expect(page.locator('#results')).to_be_visible()
    pw.expect(page.locator('#highlights-result')).to_be_visible()
    pw.expect(page.locator('#downloads a[href$="/highlights_md"]')).to_have_count(1)
    assert library.get(job.id)['highlights']
