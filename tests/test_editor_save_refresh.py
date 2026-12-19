"""A confirmed save must not be repeated when refreshing its saved revision fails."""
from copy import deepcopy

import library
from test_bilingual_saved_exports import bilingual, browser_page, _open_record


def fail_refresh_after_commit(page):
    page.evaluate('''() => {
      const original=window.fetch;
      window.saveWrites=0;
      window.failSavedRead=true;
      window.fetch=async (path,options) => {
        if(options?.method==='PUT'){
          window.saveWrites++;
          const response=await original(path,options);
          window.savedPath=path;
          return response;
        }
        if(path===window.savedPath && (!options?.method || options.method==='GET') && window.failSavedRead){
          window.failSavedRead=false;
          throw new Error('test: saved record read interrupted');
        }
        return original(path,options);
      };
    }''')


def test_confirmed_save_refresh_retries_read_without_duplicate_write(bilingual, browser_page):
    job, source, _ = bilingual
    _, page, pw = browser_page
    _open_record(page, pw, 'Bilingual record')
    fail_refresh_after_commit(page)
    first=page.get_by_label('Text of segment 1', exact=True)
    second=page.get_by_label('Text of segment 2', exact=True)
    first.fill('First correction committed.')
    page.locator('#editor-save').click()
    pw.expect(page.locator('#editor-save')).to_be_enabled()
    committed=library.get(job.id)
    assert committed['segments'][0]['text']=='First correction committed.'
    pw.expect(page.locator('#editor-message')).to_contain_text('Saved on disk')
    second.fill('Later correction after interrupted refresh.')
    page.locator('#editor-save').click()
    pw.expect(page.locator('#editor-save')).to_be_enabled()
    assert page.evaluate('window.saveWrites')==1
    assert library.get(job.id)==committed
    pw.expect(second).to_have_value('Later correction after interrupted refresh.')
    pw.expect(page.locator('#editor-message')).to_contain_text('newer edits')
    pw.expect(page.locator('#editor-downloads a[href*="translation_"]')).to_have_count(0)
    page.locator('#editor-save').click()
    pw.expect(page.locator('#editor-message')).to_contain_text('Saved.')
    assert page.evaluate('window.saveWrites')==2
    saved=library.get(job.id)
    assert saved['segments'][0]['text']=='First correction committed.'
    assert saved['segments'][1]['text']=='Later correction after interrupted refresh.'


def test_confirmed_save_refresh_does_not_overwrite_external_revision(bilingual, browser_page):
    job, source, _ = bilingual
    _, page, pw = browser_page
    _open_record(page, pw, 'Bilingual record')
    fail_refresh_after_commit(page)
    page.get_by_label('Text of segment 1', exact=True).fill('Committed correction.')
    page.locator('#editor-save').click()
    pw.expect(page.locator('#editor-save')).to_be_enabled()
    pw.expect(page.locator('#editor-message')).to_contain_text('Saved on disk')
    external=deepcopy(library.get(job.id)['segments'])
    external[0]['text']='Independent revision.'
    library.update(job.id, 'Independent title', external)
    saved=library.get(job.id)
    second=page.get_by_label('Text of segment 2', exact=True)
    second.fill('Uncommitted second correction.')
    page.locator('#editor-save').click()
    pw.expect(page.locator('#editor-message')).to_contain_text('library changed again')
    pw.expect(page.locator('#editor-save')).to_be_enabled()
    assert page.evaluate('window.saveWrites')==1
    assert library.get(job.id)==saved
    pw.expect(second).to_have_value('Uncommitted second correction.')


def test_title_only_receipt_preserves_outputs_across_repeated_refresh_failure(bilingual, browser_page):
    job, source, outputs = bilingual
    _, page, pw = browser_page
    _open_record(page, pw, 'Bilingual record')
    fail_refresh_after_commit(page)
    page.locator('#edit-title').fill('Renamed after save')
    page.locator('#editor-save').click()
    pw.expect(page.locator('#editor-message')).to_contain_text('Saved on disk')
    pw.expect(page.locator('#editor-save')).to_be_enabled()
    committed=library.get(job.id)
    assert committed['title']=='Renamed after save'
    assert committed['translations']==outputs
    page.evaluate('window.failSavedRead=true')
    page.locator('#editor-save').click()
    pw.expect(page.locator('#editor-save')).to_be_enabled()
    pw.expect(page.locator('#editor-message')).to_contain_text('Saved on disk')
    assert page.evaluate('window.saveWrites')==1
    assert library.get(job.id)==committed
    page.locator('#editor-save').click()
    pw.expect(page.locator('#editor-message')).to_contain_text('Saved. Existing translations')
    pw.expect(page.locator('#editor-downloads a[href*="translation_"]')).not_to_have_count(0)
    assert page.evaluate('window.saveWrites')==1
    assert library.get(job.id)==committed
