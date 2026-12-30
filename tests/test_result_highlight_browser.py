"""Chromium and real saved-record API: stale result highlights must not misattribute cues."""
from copy import deepcopy
import os

import pytest
from fastapi.testclient import TestClient

import app
import library


@pytest.mark.skipif(not os.environ.get('LINKSCRIBE_BROWSER_EXECUTABLE'), reason='Explicit Chromium executable required')
def test_result_highlight_rejects_changed_speaker(tmp_path, monkeypatch):
    from playwright import sync_api as pw
    segments = [{'start': 0., 'end': 2., 'text': 'Καλημέρα κόσμε.'},
                {'start': 2., 'end': 4., 'text': 'Three items approved.'}]
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    monkeypatch.setattr(app, '_captions', lambda *_: (deepcopy(segments), 'el'))
    with TestClient(app.app) as client, pw.sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.environ['LINKSCRIBE_BROWSER_EXECUTABLE'], args=['--no-sandbox'])
        try:
            page = browser.new_page()
            page.set_default_timeout(5000)
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            def bridge(_source, path, method, headers, body):
                assert path.startswith('/api/')
                response = client.request(method, path, headers=headers, content=body)
                return {'status': response.status_code, 'body': response.text}
            page.expose_binding('qaRequest', bridge)
            html = client.get('/').text
            setup = '''<script>
            window.fetch=async(path,options={})=>{
              const headers={...options.headers};let body=options.body||null;
              if(body instanceof FormData){body=new URLSearchParams(body).toString();headers['Content-Type']='application/x-www-form-urlencoded';}
              const result=await window.qaRequest(path,options.method||'GET',headers,body);
              return new Response(result.body,{status:result.status,headers:{'Content-Type':'application/json'}});
            };
            </script>'''
            page.set_content(html.replace('<script>\n(() => {', setup+'<script>\n(() => {',1))
            page.locator('#url').fill('https://www.youtube.com/watch?v=QaSuccess01')
            page.locator('#mode').select_option('captions')
            page.locator('#highlights').check()
            page.locator('#consent').check()
            page.locator('#submit').click()
            result = page.locator('#highlights-result')
            pw.expect(result).to_be_visible(timeout=20000)
            button = result.get_by_role('button', name='00:00–00:04 · View source segments 1–2')
            pw.expect(button).to_be_visible()
            item, = client.get('/api/library').json()['items']
            path = '/api/library/' + item['id']
            before = client.get(path).json()
            # External editor changes speaker and regenerates legitimate highlights.
            # Aggregate time, text and cue indices remain identical.
            revised = deepcopy(before['segments'])
            revised[1]['speaker'] = 'Speaker 2'
            response = client.put(path, json={'title': before['title'], 'segments': revised,
                                              'expected_updated_at': before['updated_at']})
            assert response.status_code == 200 and response.json()['source_changed'], response.text
            response = client.post(path+'/highlights')
            assert response.status_code == 200, response.text
            after = client.get(path).json()
            assert before['highlights']['excerpts'] == after['highlights']['excerpts']
            assert before['highlights']['source_sha256'] != after['highlights']['source_sha256']
            button.click()
            pw.expect(page.locator('#editor')).to_be_visible()
            pw.expect(page.locator('#editor-message')).to_contain_text('requested highlight is no longer available')
            pw.expect(page.get_by_label('Speaker of segment 2')).to_have_value('Speaker 2')
            pw.expect(page.locator('#editor-highlights-result')).to_contain_text('Speaker label: Speaker 2')
            assert client.get(path).json() == after
            assert not errors, errors
        finally:
            browser.close()
