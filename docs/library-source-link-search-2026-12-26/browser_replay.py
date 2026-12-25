"""Replay the saved-source search UI against a retained real SQLite artifact.

Run from the repository root with PYTHONPATH=. and the extracted artifact DB.
Uses a local test-only Fetch bridge; no real browser HTTP or native inference.
"""
import shutil
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from playwright.sync_api import sync_playwright, expect
import library

with tempfile.TemporaryDirectory() as work, sync_playwright() as pw:
    library.DB_FILE = Path(work)/'library.sqlite3'
    shutil.copyfile(sys.argv[1], library.DB_FILE)
    expected = {'d5b8cd8defcb4a04bf84826200aca28b', '5709ddce23dd421b86eb6aa2fc9eeca4'}
    assert {r['id'] for r in library.list_items()} == expected
    browser = pw.chromium.launch(executable_path=sys.argv[2] if len(sys.argv) > 2 else '/usr/bin/chromium', args=['--no-sandbox','--disable-dev-shm-usage'])
    html=Path('static/index.html').read_text()
    for width in (320,1440):
        page=browser.new_page(viewport={'width':width,'height':900})
        errors=[]; requests=[]
        page.on('pageerror', lambda e: errors.append(str(e)))
        def fetch(url):
            parts=urlsplit(url)
            if parts.path=='/api/library':
                query=parse_qs(parts.query,keep_blank_values=True)
                text=query.get('q',[''])[0]
                before=None
                if 'before_created_at' in query: before=(float(query['before_created_at'][0]),query['before_id'][0])
                response=library.list_page(text,limit=1,before=before)
                requests.append((text,[row['id'] for row in response['items']]))
                return response
            if parts.path=='/api/batches': return {'items':[]}
            if parts.path.startswith('/api/library/'):
                identifier=parts.path.rsplit('/',1)[1]
                return library.get(identifier)
            raise AssertionError(url)
        page.expose_function('localSqliteFetch',fetch)
        page.evaluate("() => { window.fetch = async (url) => new Response(JSON.stringify(await window.localSqliteFetch(url)), {status:200, headers:{'Content-Type':'application/json'}}); }")
        page.set_content(html)
        page.locator('#tab-library').click()
        expect(page.locator('.library-item')).to_have_count(1)
        search=page.locator('#library-search')
        assert 'video links' in search.get_attribute('placeholder')
        search.fill('https://dai.ly/xbvubxi');search.press('Enter')
        page.wait_for_function("document.querySelector('#library-items .library-item') !== null")
        expect(page.locator('#library-more')).to_be_visible()
        page.locator('#library-more').click()
        expect(page.locator('.library-item')).to_have_count(2)
        matched={i for query, records in requests if query=='https://dai.ly/xbvubxi' for i in records}
        assert matched == expected, (requests,expected)
        page.locator('.library-item button').first.click()
        expect(page.locator('#editor')).to_be_visible()
        expect(page.locator('#edit-title')).to_have_value('فيلم  🎬 Tears of Steel | معركة المستقبل بدأت')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        assert not errors,errors
        print(width, 'passed actual Chromium UI with local SQLite route bridge; two records found and editor opened')
        page.close()
    browser.close()
