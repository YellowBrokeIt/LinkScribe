"""A save receipt must not strand or overwrite a reopened editor snapshot."""
from copy import deepcopy

import pytest

import library
from test_bilingual_saved_exports import bilingual, browser_page, _open_record


def start_delayed_save(page):
    page.on('dialog', lambda dialog: dialog.accept())
    page.evaluate('''() => {
      const original=window.fetch;
      window.fetch=async (path,options) => {
        if(options?.method==='PUT' && window.delayNextSave){
          window.delayNextSave=false;
          await new Promise(resolve=>window.releasePendingSave=resolve);
        }
        return original(path,options);
      };
      window.delayNextSave=true;
    }''')
    page.get_by_label('Text of segment 1', exact=True).fill('First committed correction.')
    page.get_by_label('Speaker of segment 1', exact=True).fill('Earlier corrected speaker')
    page.locator('#editor-save').click()
    page.wait_for_function("typeof window.releasePendingSave === 'function'")


@pytest.mark.parametrize('dirty', [False, True])
def test_reopened_old_snapshot_reconciles_save(bilingual, browser_page, dirty):
    job, source, _ = bilingual
    _, page, pw = browser_page
    _open_record(page, pw, 'Bilingual record')
    start_delayed_save(page)
    page.locator('#editor-close').click()
    _open_record(page, pw, 'Bilingual record')
    first = page.get_by_label('Text of segment 1', exact=True)
    second = page.get_by_label('Text of segment 2', exact=True)
    pw.expect(first).to_have_value(source[0]['text'])
    if dirty:
        second.fill('Newer correction on another segment.')
        page.get_by_label('Speaker of segment 2', exact=True).fill('Newer speaker')
        page.locator('#edit-title').fill('Newer title')
    page.evaluate('window.releasePendingSave()')
    pw.expect(page.locator('#editor-save')).to_be_enabled()
    pw.expect(first).to_have_value('First committed correction.')
    pw.expect(page.get_by_label('Speaker of segment 1', exact=True)).to_have_value('Earlier corrected speaker')
    pw.expect(page.locator('#editor-translation-note')).to_be_hidden()
    pw.expect(page.locator('#editor-downloads a[href*="translation_"]')).to_have_count(0)
    if dirty:
        pw.expect(second).to_have_value('Newer correction on another segment.')
        pw.expect(page.locator('#edit-title')).to_have_value('Newer title')
        page.locator('#editor-save').click()
        pw.expect(page.locator('#editor-message')).to_contain_text('Saved.')
        saved=library.get(job.id)
        assert saved['title']=='Newer title'
        assert saved['segments'][1]['text']=='Newer correction on another segment.'
        assert saved['segments'][1]['speaker']=='Newer speaker'
        assert saved['segments'][0]['text']=='First committed correction.'
        assert saved['segments'][0]['speaker']=='Earlier corrected speaker'
    else:
        pw.expect(second).to_have_value(source[1]['text'])


def test_reopened_newer_snapshot_not_rebased(bilingual, browser_page):
    job, source, _ = bilingual
    _, page, pw = browser_page
    _open_record(page, pw, 'Bilingual record')
    # Hold the response AFTER the real first edit has committed.
    page.on('dialog', lambda dialog: dialog.accept())
    page.get_by_label('Text of segment 1', exact=True).fill('Earlier correction.')
    page.evaluate('window.holdSave = true')
    page.locator('#editor-save').click()
    page.wait_for_function("typeof window.releaseSave === 'function'")
    changed=deepcopy(source)
    changed[0]['text']='Different external revision.'
    library.update(job.id, 'Bilingual record', changed)
    page.locator('#editor-close').click()
    _open_record(page, pw, 'Bilingual record')
    first=page.get_by_label('Text of segment 1', exact=True)
    pw.expect(first).to_have_value('Different external revision.')
    first.fill('Newer correction to external source.')
    page.evaluate('window.releaseSave(); window.holdSave=false')
    pw.expect(page.locator('#editor-save')).to_be_enabled()
    pw.expect(first).to_have_value('Newer correction to external source.')
    page.locator('#editor-save').click()
    pw.expect(page.locator('#editor-message')).to_contain_text('Saved.')
    assert library.get(job.id)['segments'][0]['text']=='Newer correction to external source.'


def test_delayed_open_response_is_not_stale_after_save(bilingual, browser_page):
    job, source, _ = bilingual
    _, page, pw = browser_page
    _open_record(page, pw, 'Bilingual record')
    start_delayed_save(page)
    page.locator('#editor-close').click()
    page.evaluate('''id => {
      const original=window.fetch;
      window.delayNextOpen=true;
      window.fetch=async (path,options) => {
        const response=await original(path,options);
        if(window.delayNextOpen && path==='/api/library/'+id && (!options?.method || options.method==='GET')){
          window.delayNextOpen=false;
          await new Promise(resolve=>window.releasePendingOpen=resolve);
        }
        return response;
      };
    }''',job.id)
    page.locator('.library-item').filter(has_text='Bilingual record').get_by_role('button',name='Open / edit').click()
    page.wait_for_function("typeof window.releasePendingOpen === 'function'")
    page.evaluate('window.releasePendingSave()')
    pw.expect(page.locator('#editor-save')).to_be_enabled()
    assert library.get(job.id)['segments'][0]['text']=='First committed correction.'
    page.evaluate('window.releasePendingOpen()')
    pw.expect(page.locator('#editor')).to_be_visible()
    pw.expect(page.get_by_label('Text of segment 1',exact=True)).to_have_value('First committed correction.')
    pw.expect(page.locator('#editor-translation-note')).to_be_hidden()
