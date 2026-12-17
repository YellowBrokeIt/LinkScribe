"""Real Chromium selection races, with explicitly controlled API responses."""
import os
from pathlib import Path

import pytest


@pytest.fixture
def view_page():
    executable = os.environ.get('LINKSCRIBE_BROWSER_EXECUTABLE')
    if not executable:
        pytest.skip('Explicit Chromium executable required')
    from playwright import sync_api as pw
    html = (Path(__file__).resolve().parents[1] / 'static/index.html').read_text(encoding='utf-8')
    setup = """<script>
    window.pending = [];
    window.historyPending = [];
    window.holdHistory = false;
    window.historyItems = null;
    const jsonResponse = data => new Response(JSON.stringify(data), {headers:{'Content-Type':'application/json'}});
    window.fetch = async (path, options={}) => {
      if(path.startsWith('/api/library?')) return jsonResponse({items:[]});
      if(path==='/api/batches' && window.holdHistory) return new Promise(resolve=>window.historyPending.push(resolve));
      if(path==='/api/batches' && window.historyItems) return jsonResponse({items:window.historyItems});
      if(path==='/api/batches') return jsonResponse({items:[
        {id:'older',completed:0,total:1,failed:0,status:'working'},
        {id:'newer',completed:1,total:1,failed:0,status:'done'}]});
      if(path==='/api/batch' && options.method==='POST') return jsonResponse({id:'active'});
      if(path.startsWith('/api/batches/')) return new Promise(resolve=>window.pending.push({id:path.split('/').pop(),resolve}));
      throw Error('Unexpected request: '+path);
    };
    window.reply = (id,status,stage) => {
      const index=window.pending.findIndex(item=>item.id===id);
      if(index<0) throw Error('No pending request: '+id);
      window.pending.splice(index,1)[0].resolve(jsonResponse({id,status,stage,completed:status==='done'?1:0,total:1,failed:0,jobs:[]}));
    };
    </script>"""
    with pw.sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=executable, args=['--no-sandbox'])
        page = browser.new_page()
        page.set_default_timeout(5000)
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.set_content(html.replace('<script>\n(() => {', setup+'<script>\n(() => {', 1))
        yield page, pw
        assert not errors, errors
        browser.close()


def pending(page, identifier):
    page.wait_for_function('id => window.pending.some(item=>item.id===id)', arg=identifier)


def reply(page, identifier, status, stage):
    page.evaluate('args=>window.reply(...args)', [identifier, status, stage])


def choose_history(page, index):
    page.locator('#saved-batches button').nth(index).click()


def test_last_history_selection_wins(view_page):
    page, pw = view_page
    page.locator('#tab-library').click()
    choose_history(page, 0)
    pending(page, 'older')
    choose_history(page, 1)
    pending(page, 'newer')
    reply(page, 'newer', 'done', 'Newer selection')
    pw.expect(page.locator('#batch-progress')).to_contain_text('Newer selection')
    reply(page, 'older', 'done', 'Stale older response')
    page.wait_for_timeout(100)
    pw.expect(page.locator('#batch-progress')).to_contain_text('Newer selection')
    pw.expect(page.locator('#batch-download a')).to_have_attribute('href', '/api/batches/newer/download')


def test_history_poll_cannot_unlock_or_replace_active_submission(view_page):
    page, pw = view_page
    page.locator('#tab-batch').click()
    page.locator('#batch-urls').fill('https://vimeo.com/123456789')
    page.locator('#consent').check()
    page.locator('#submit').click()
    pending(page, 'active')
    page.locator('#tab-library').click()
    choose_history(page, 0)
    pending(page, 'older')
    reply(page, 'older', 'working', 'Older selected batch')
    pw.expect(page.locator('#batch-progress')).to_contain_text('Older selected batch')
    reply(page, 'active', 'working', 'Active processing')
    pending(page, 'older')
    pending(page, 'active')
    reply(page, 'older', 'done', 'Older batch finished')
    pw.expect(page.locator('#batch-progress')).to_contain_text('Older batch finished')
    pw.expect(page.locator('#submit')).to_be_disabled()
    reply(page, 'active', 'done', 'Active batch finished')
    pw.expect(page.locator('#submit')).to_be_enabled()
    pw.expect(page.locator('#status-detail')).to_have_text('Active batch finished')
    pw.expect(page.locator('#batch-progress')).to_contain_text('Older batch finished')
    pw.expect(page.locator('#batch-download a')).to_have_attribute('href', '/api/batches/older/download')


def test_new_submission_invalidates_inflight_history_selection(view_page):
    page, pw = view_page
    page.locator('#tab-library').click()
    choose_history(page, 0)
    pending(page, 'older')
    page.locator('#tab-batch').click()
    page.locator('#batch-urls').fill('https://vimeo.com/123456789')
    page.locator('#consent').check()
    page.locator('#submit').click()
    pending(page, 'active')
    reply(page, 'active', 'done', 'New submission finished')
    pw.expect(page.locator('#batch-progress')).to_contain_text('New submission finished')
    reply(page, 'older', 'done', 'Stale older response')
    page.wait_for_timeout(100)
    pw.expect(page.locator('#batch-progress')).to_contain_text('New submission finished')
    pw.expect(page.locator('#batch-download a')).to_have_attribute('href', '/api/batches/active/download')


def _history_refresh(page):
    page.locator('#tab-library').click()


def _history_reply(page, index, *, completed=1, error=False):
    page.evaluate("""({index,completed,error})=>{
      const resolve=window.historyPending[index];
      if(error) resolve(new Response(JSON.stringify({detail:'Old request failed'}),{status:503,headers:{'Content-Type':'application/json'}}));
      else resolve(jsonResponse({items:[{id:'active',completed,total:1,failed:0,status:completed?'done':'working'}]}));
    }""", dict(index=index, completed=completed, error=error))


@pytest.mark.parametrize('old_error', [False, True])
def test_latest_history_list_response_wins(view_page, old_error):
    page, pw = view_page
    page.evaluate('window.holdHistory=true')
    _history_refresh(page)
    page.wait_for_function('window.historyPending.length === 1')
    _history_refresh(page)
    page.wait_for_function('window.historyPending.length === 2')
    _history_reply(page, 1)
    pw.expect(page.locator('#saved-batches')).to_contain_text('1/1 processed')
    _history_reply(page, 0, completed=0, error=old_error)
    page.wait_for_timeout(100)
    pw.expect(page.locator('#saved-batches')).to_contain_text('1/1 processed')
    pw.expect(page.locator('#saved-batches button')).to_have_count(1)


def test_active_completion_refreshes_visible_history_without_replacing_selection(view_page):
    page, pw = view_page
    page.locator('#tab-batch').click()
    page.locator('#batch-urls').fill('https://vimeo.com/123456789')
    page.locator('#consent').check()
    page.locator('#submit').click()
    pending(page, 'active')
    page.locator('#tab-library').click()
    choose_history(page, 1)
    pending(page, 'newer')
    reply(page, 'newer', 'done', 'Selected previous batch')
    pw.expect(page.locator('#batch-progress')).to_contain_text('Selected previous batch')
    page.evaluate("window.historyItems=[{id:'active',completed:1,total:1,failed:0,status:'done'}]")
    reply(page, 'active', 'done', 'Active finished')
    pw.expect(page.locator('#submit')).to_be_enabled()
    pw.expect(page.locator('#saved-batches button')).to_have_count(1)
    pw.expect(page.locator('#saved-batches')).to_contain_text('1/1 processed')
    pw.expect(page.locator('#batch-progress')).to_contain_text('Selected previous batch')
    pw.expect(page.locator('#batch-download a')).to_have_attribute('href', '/api/batches/newer/download')


def test_latest_history_error_is_not_hidden_by_old_success(view_page):
    page, pw = view_page
    page.evaluate('window.holdHistory=true')
    _history_refresh(page)
    page.wait_for_function('window.historyPending.length === 1')
    _history_refresh(page)
    page.wait_for_function('window.historyPending.length === 2')
    _history_reply(page, 1, error=True)
    pw.expect(page.locator('#saved-batches')).to_contain_text('Could not read batch history')
    _history_reply(page, 0)
    page.wait_for_timeout(100)
    pw.expect(page.locator('#saved-batches')).to_contain_text('Could not read batch history')
    pw.expect(page.locator('#saved-batches button')).to_have_count(0)
