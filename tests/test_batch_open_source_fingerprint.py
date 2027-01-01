"""Batch navigation binds an actual HTTP/SQLite result to its original source.

Chromium uses an explicit HTTP bridge; native recognition and provider access
are controlled by the process fixture, not quality evidence.
"""
import hashlib
import json
import os
import sqlite3

import pytest
from test_http_receipt_restart import server, submit, wait_done, ok


@pytest.mark.skipif(not os.environ.get('LINKSCRIBE_BROWSER_EXECUTABLE'),
                    reason='Explicit browser executable required')
@pytest.mark.parametrize('action', ['Open', 'Transcript context · 00:00:01–00:00:02'])
def test_batch_open_rejects_replaced_source_after_restart(tmp_path, action):
    from playwright import sync_api as pw
    with server(tmp_path, 1) as (client, _):
        batch_id = ok(submit(client, 'batch')).json()['id']
        path = '/api/batches/' + batch_id
        batch = wait_done(client, path)
        item = next(i for i in batch['jobs'] if i['status'] == 'done')
        item_id, source = item['library_id'], item['source']
    warning = ('Review audio at 00:00:01–00:00:02: sound may be missing from the transcript '
               'or may be non-speech. Original recognized text retained.')
    with sqlite3.connect(tmp_path / 'library.sqlite3') as db:
        db.execute('UPDATE transcripts SET processing_metadata=? WHERE id=?',
                   (json.dumps({'warnings': [warning]}), item_id))
    with server(tmp_path, 2) as (client, _), pw.sync_playwright() as playwright:
        batch = ok(client.get(path)).json()
        original = ok(client.get('/api/library/' + item_id)).json()
        browser = playwright.chromium.launch(executable_path=os.environ['LINKSCRIBE_BROWSER_EXECUTABLE'],
                                              args=['--no-sandbox'])
        try:
            page = browser.new_page()
            page.set_default_timeout(5000)
            requests = []
            def bridge(_source, url, method, headers, body):
                requests.append(url)
                response = client.request(method, url, headers=headers, content=body)
                return {'status': response.status_code, 'body': response.text}
            page.expose_binding('qaRequest', bridge)
            setup = '''<script>
            Object.defineProperty(window, 'sessionStorage', {value: {getItem:()=>null,setItem:()=>{},removeItem:()=>{}}});
            window.fetch=async (path,options={})=>{
              const result=await window.qaRequest(path,options.method||'GET',options.headers||{},options.body||null);
              return new Response(result.body,{status:result.status,headers:{'Content-Type':'application/json'}});
            };
            </script>'''
            html = ok(client.get('/')).text.replace('<script>\n(() => {', setup+'<script>\n(() => {', 1)
            before, after = html.rsplit('})();', 1)
            page.set_content(before+'window.qaHooks={renderBatch,verifyBatchStatus};})();'+after)
            page.evaluate('b=>{qaHooks.verifyBatchStatus(b,b.id);qaHooks.renderBatch(b)}', batch)
            target = page.locator('#batch-list .batch-item').filter(has_text=original['title'])
            target.get_by_role('button', name=action, exact=True).click()
            pw.expect(page.locator('#edit-title')).to_have_value(original['title'])
            page.locator('#editor-close').click()
            replacement = 'https://vimeo.com/12345671'
            with sqlite3.connect(tmp_path/'library.sqlite3') as db:
                db.execute('UPDATE transcripts SET source=?, title=? WHERE id=?',
                           (replacement, 'Unrelated recording', item_id))
            target.get_by_role('button', name=action, exact=True).click()
            pw.expect(page.locator('#status-box')).to_contain_text('Cannot open transcript')
            pw.expect(page.locator('#editor')).to_be_hidden()
            expected = hashlib.sha256(source.encode()).hexdigest()
            assert requests.count('/api/library/'+item_id+'?source_fingerprint='+expected) == 2
            record = ok(client.get('/api/library/'+item_id)).json()
            assert record['source'] == replacement and record['title'] == 'Unrelated recording'
            assert next(i for i in ok(client.get(path)).json()['jobs'] if i['id']==item_id)['library_id'] == ''
        finally:
            browser.close()
