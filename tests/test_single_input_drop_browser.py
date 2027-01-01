"""Real Chromium controls: single input must not silently discard dropped media."""
import os
from pathlib import Path

import pytest


@pytest.fixture
def page():
    executable = os.environ.get("LINKSCRIBE_BROWSER_EXECUTABLE")
    if not executable:
        pytest.skip("Explicit Chromium executable required")
    from playwright import sync_api as pw
    html = (Path(__file__).resolve().parents[1] / "static/index.html").read_text(encoding="utf-8")
    with pw.sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=executable, args=["--no-sandbox"])
        page = browser.new_page()
        page.set_default_timeout(4000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.set_content(html)
        try:
            yield page
            assert not errors, errors
        finally:
            browser.close()


def drop_files(page, names):
    page.evaluate("""names=>{
      const transfer=new DataTransfer();
      for(const name of names)transfer.items.add(new File(['fixture'],name,{type:'audio/wav'}));
      document.querySelector('#dropzone').dispatchEvent(new DragEvent('drop',{bubbles:true,cancelable:true,dataTransfer:transfer}));
    }""", names)


def chosen_files(page):
    return page.locator('#file').evaluate('input=>Array.from(input.files,file=>file.name)')


def drop_link(page, mime, value):
    page.evaluate("""([mime,value])=>{
      const transfer=new DataTransfer();transfer.setData(mime,value);
      document.querySelector('#url').dispatchEvent(new DragEvent('drop',{bubbles:true,cancelable:true,dataTransfer:transfer}));
    }""", [mime, value])


def test_multiple_recordings_are_not_silently_truncated(page):
    page.locator('#tab-upload').click()
    drop_files(page, ['first.wav'])
    assert chosen_files(page) == ['first.wav']
    drop_files(page, ['second.wav', 'third.wav'])
    assert chosen_files(page) == ['first.wav']
    assert 'one file' in page.locator('#upload-drop-feedback').inner_text().lower()
    drop_files(page, ['replacement.wav'])
    assert chosen_files(page) == ['replacement.wav']
    assert page.locator('#upload-drop-feedback').is_hidden()


def test_multiple_files_cannot_be_submitted_even_if_input_is_populated(page):
    page.locator('#tab-upload').click()
    page.evaluate("""()=>{
      const transfer=new DataTransfer();
      for(const name of ['one.wav','two.wav'])transfer.items.add(new File(['fixture'],name));
      document.querySelector('#file').files=transfer.files;
      window.requests=0;
      window.XMLHttpRequest=class {constructor(){window.requests++;throw Error('Unexpected request');}};
    }""")
    assert len(chosen_files(page)) == 2
    page.locator('#consent').check()
    page.locator('#submit').click()
    assert 'one file' in page.locator('#status-detail').inner_text().lower()
    assert page.evaluate('window.requests') == 0


@pytest.mark.parametrize('mime', ['text/uri-list', 'text/plain'])
def test_multiple_dropped_links_require_batch(page, mime):
    original = 'https://vimeo.com/12345678'
    page.locator('#url').fill(original)
    drop_link(page, mime, 'https://vimeo.com/12345679\r\nhttps://vimeo.com/12345680')
    assert page.locator('#url').input_value() == original
    assert 'batch' in page.locator('#link-drop-feedback').inner_text().lower()
    drop_link(page, mime, 'https://vimeo.com/12345681')
    assert page.locator('#url').input_value() == 'https://vimeo.com/12345681'
    assert page.locator('#link-drop-feedback').is_hidden()


def test_uri_list_comments_are_not_selected_as_the_link(page):
    drop_link(page, 'text/uri-list', '# Browser drag metadata\r\n\r\nhttps://vimeo.com/12345678\r\n')
    assert page.locator('#url').input_value() == 'https://vimeo.com/12345678'
