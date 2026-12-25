"""Saved batches with identical counts must remain distinguishable after restart."""
import hashlib
import os
from pathlib import Path
import zipfile

import pytest
from fastapi.testclient import TestClient

import app
import batch_store
import library

OPTIONS = dict(mode='audio', language='auto', model='small', speakers=False,
               target='none', summary=False, highlights=False)
TITLE = 'Ελληνικά <img src=x onerror=alert(1)> & English'
SOURCE = 'https://vimeo.com/12345678'


@pytest.fixture
def history(tmp_path, monkeypatch):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    calls = []
    monkeypatch.setattr(app.pool, 'submit', lambda *args: calls.append(args))
    artifact = os.environ.get('LINKSCRIBE_HISTORY_ARTIFACT')
    actual = None
    if artifact:
        raw = Path(artifact).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == 'd7ec6c2874687d438be40b2a2a3c348b80c2478ee039ede7c88fe1dfcc3ca947'
        with zipfile.ZipFile(artifact) as archive:
            library.DB_FILE.write_bytes(archive.read('library.sqlite3'))
        actual, = batch_store.recent()
    for batch_id, job_id, title, source, stamp in (
        ('a'*32, '1'*32, TITLE, SOURCE, 1760000000),
        ('b'*32, '2'*32, 'Another recording', 'https://vimeo.com/87654321', 1760000060),
        ('c'*32, '3'*32, 'Damaged order', SOURCE, 1760000120),
    ):
        batch_store.create(batch_id, [dict(id=job_id, source=source, title=title)], OPTIONS)
        batch_store.mark_item(job_id, 'error', error='Provider unavailable')
        batch_store.mark_batch(batch_id, 'done')
        with library._transaction() as db:
            db.execute('UPDATE batch_queue SET created_at=? WHERE id=?', (stamp, batch_id))
    with library._transaction() as db:
        db.execute("UPDATE batch_queue SET created_at=CAST(X'FF' AS TEXT) WHERE id=?", ('c'*32,))
        db.execute('UPDATE batch_queue_items SET position=99 WHERE job_id=?', ('3'*32,))
    with TestClient(app.app) as client:
        yield client, actual
    assert not calls


def test_history_identity_and_damage(history):
    client, actual = history
    before = library.DB_FILE.read_bytes()
    rows = {r['id']: r for r in client.get('/api/batches').json()['items']}
    for key, title, source, timestamp in (
        ('a'*32, TITLE, SOURCE, 1760000000),
        ('b'*32, 'Another recording', 'https://vimeo.com/87654321', 1760000060),
    ):
        assert rows[key]['first_item'] == {'title': title, 'source': source}
        assert rows[key]['created_at'] == timestamp
        assert rows[key]['completed'] == rows[key]['failed'] == 1
    damaged = rows['c'*32]
    assert damaged['created_at'] is None and damaged['first_item'] is None
    assert damaged['timestamp_warning']
    if actual:
        item = actual['jobs'][0]
        row = rows[actual['id']]
        assert row['first_item'] == {k: item[k] for k in ('title', 'source')}
        assert row['created_at'] == actual['created_at']
        detail = client.get(f"/api/batches/{actual['id']}").json()
        assert detail['failed'] == 1 and detail['completed'] == 2
    assert library.DB_FILE.read_bytes() == before


def test_history_preview_is_bounded(history):
    client, _ = history
    with library._transaction() as db:
        db.execute('UPDATE batch_queue_items SET title=?,source=? WHERE job_id=?',
                   ('α'*500, 'https://vimeo.com/'+'1'*500, '1'*32))
    item = next(r for r in client.get('/api/batches').json()['items'] if r['id'] == 'a'*32)
    assert item['first_item']['title'] == 'α'*179+'…'
    assert len(item['first_item']['source']) == 256
    assert item['first_item']['source'].endswith('…')
    assert batch_store.get('a'*32)['jobs'][0]['title'] == 'α'*500


@pytest.mark.parametrize('width', [320, 1440])
def test_history_identity_in_chromium(history, width):
    executable = os.environ.get('LINKSCRIBE_BROWSER_EXECUTABLE')
    if not executable:
        pytest.skip('Explicit Chromium executable required')
    from playwright import sync_api as pw
    client, actual = history
    requests, errors = [], []
    with pw.sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=executable, args=['--no-sandbox'])
        try:
            page = browser.new_page(viewport={'width': width, 'height': 850})
            page.on('pageerror', lambda e: errors.append(str(e)))
            def bridge(_source, path):
                requests.append(path)
                response = client.get(path)
                return {'status': response.status_code, 'body': response.text}
            page.expose_binding('qaHistory', bridge)
            setup = """<script>window.fetch=async(path)=>{
              const r=await window.qaHistory(path);
              return new Response(r.body,{status:r.status,headers:{'Content-Type':'application/json'}});
            };</script>"""
            html = client.get('/').text
            page.set_content(html.replace('<script>\n(() => {', setup+'<script>\n(() => {', 1))
            page.locator('#tab-library').click()
            rows = page.locator('#saved-batches .batch-item')
            pw.expect(rows).to_have_count(4 if actual else 3)
            first = rows.filter(has_text=TITLE)
            pw.expect(first).to_have_count(1)
            pw.expect(first).to_contain_text(SOURCE)
            pw.expect(first).to_contain_text('1/1 processed')
            pw.expect(first).to_contain_text(page.evaluate('new Date(1760000000*1000).toLocaleString()'))
            pw.expect(first).to_contain_text('Batch aaaaaaaa')
            assert first.locator('img').count() == 0
            damaged = rows.filter(has_text='Creation time unavailable')
            pw.expect(damaged).to_have_count(1)
            pw.expect(damaged).to_contain_text('Saved batch timestamps could not be read')
            assert not any(path.startswith('/api/batches/') for path in requests)
            first.get_by_role('button', name='View', exact=True).click()
            pw.expect(page.locator('#batch-download a')).to_have_attribute('href', '/api/batches/'+'a'*32+'/download')
            pw.expect(page.locator('#batch-list')).to_contain_text(TITLE)
            if actual:
                live = rows.filter(has_text=actual['jobs'][0]['title'])
                pw.expect(live).to_have_count(1)
                live.get_by_role('button', name='View', exact=True).click()
                pw.expect(page.locator('#batch-download a')).to_have_attribute('href', f"/api/batches/{actual['id']}/download")
                pw.expect(page.locator('#batch-progress')).to_contain_text('2/2 completed · 1 failed')
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            assert not errors
        finally:
            browser.close()
