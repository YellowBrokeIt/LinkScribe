"""Real Chromium DOM/ASGI, SQLite and audio advisory navigation.

The native recognition/acquisition boundaries are controlled, not accuracy tests.
Run with LINKSCRIBE_BROWSER_EXECUTABLE=/usr/bin/chromium pytest -q this file.
"""
import io
import json
import os
from pathlib import Path
import shutil
import time
from types import SimpleNamespace
import wave
import zipfile

import numpy as np
import pytest
from fastapi.testclient import TestClient

import app
import library
from asr_coverage_review import RATE, review_warning


def owned_fixture(path):
    # 35 cues cross the editor's 30-row page boundary. Two unrecognized sound
    # islands and one stretched repeated cue exercise both kinds of advice.
    raw = np.zeros(290 * RATE, dtype='<i2')
    rows = []
    for i in range(35):
        start = i * 8
        end = start + (13 if i == 34 else 2.5)
        text = 'These five words are repeated.' if i in (0, 34) else f'Owned segment number {i+1}.'
        rows.append(dict(start=float(start), end=float(end), text=text))
        raw[start*RATE:int((start+2.5)*RATE)] = 100
    for a,b in [(4,6.5),(244,246.5),(280,283)]:
        raw[int(a*RATE):int(b*RATE)] = 100
    with wave.open(str(path), 'wb') as stream:
        stream.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
        stream.writeframes(raw.tobytes())
    audio = raw.astype(np.float32)/32768
    return rows, audio, review_warning(audio, rows)


def decode_owned_wave(path, sampling_rate=RATE):
    with wave.open(str(path), 'rb') as stream:
        assert (stream.getnchannels(), stream.getsampwidth(), stream.getframerate()) == (1, 2, sampling_rate)
        return np.frombuffer(stream.readframes(stream.getnframes()), dtype='<i2').astype(np.float32)/32768


@pytest.mark.skipif(not os.environ.get('LINKSCRIBE_BROWSER_EXECUTABLE'), reason='Explicit browser executable required')
def test_audio_review_navigation(tmp_path, monkeypatch):
    from playwright import sync_api as pw
    executable = os.environ['LINKSCRIBE_BROWSER_EXECUTABLE']
    assert shutil.which(executable) or Path(executable).is_file()
    media = tmp_path/'owned.wav'
    rows, audio, warning = owned_fixture(media)
    assert warning == ('Review audio at 00:00:04–00:00:07, 00:04:04–00:04:07, 00:04:32–00:04:45: '
                       'sound may be missing from the transcript or may be non-speech. Original recognized text retained.')
    monkeypatch.setattr(library, 'DB_FILE', tmp_path/'library.sqlite3')
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path/'jobs')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    monkeypatch.setattr(app, '_decode_bounded_audio', decode_owned_wave)
    def check_duration(path):
        assert len(decode_owned_wave(path)) <= 7200*RATE
    monkeypatch.setattr(app, '_check_uploaded_duration', check_duration)
    native_calls = []
    def transcribe(value, **options):
        assert np.array_equal(value, audio)
        native_calls.append(options)
        return iter(SimpleNamespace(**s, no_speech_prob=.1) for s in rows), SimpleNamespace(language='en')
    monkeypatch.setattr(app, '_whisper_model', lambda _: SimpleNamespace(transcribe=transcribe))
    def download(job_id, source):
        if source.video_id == 'ReviewFail1':
            raise app.ReadableError('Controlled provider access failure')
        path = app.jobs[job_id].workdir/'input.wav'
        shutil.copyfile(media, path)
        return path, 'Owned batch recording'
    monkeypatch.setattr(app, '_download_source_audio', download)

    def button(target, label):
        return target.get_by_role('button', name='Transcript context · '+label, exact=True)

    with pw.sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=executable, args=['--no-sandbox'])
        context = browser.new_context(viewport={'width': 1440, 'height': 900})
        page = context.new_page()
        page.set_default_timeout(12000)
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        # DOM/ASGI bridge; browser HTTP and multipart transport are not tested.
        def bridge(_source, path, method, headers, body):
            assert path.startswith('/api/')
            response = client.request(method, path, headers=headers, content=body)
            return {'status': response.status_code, 'body': response.text}
        page.expose_binding('qaRequest', bridge)
        setup = """<script>
        window.fetch = async (path, options={}) => {
          const headers = {...options.headers};
          let body = options.body || null;
          if(body instanceof FormData){
            body = new URLSearchParams(body).toString();
            headers['Content-Type'] = 'application/x-www-form-urlencoded';
          }
          const result = await window.qaRequest(path, options.method || 'GET', headers, body);
          return new Response(result.body, {status: result.status, headers: {'Content-Type':'application/json'}});
        };
        </script>"""
        def load():
            html = client.get('/').text.replace('<script>\n(() => {', setup+'<script>\n(() => {', 1)
            assert html.count('})();')>=1
            before, after = html.rsplit('})();', 1)
            page.set_content(before+'window.qaHooks={showResults,audioReviewRegions,reviewSourceContext,renderWarnings};})();'+after)

        try:
            with TestClient(app.app) as client:
                load()
                suffix = ': sound may be missing from the transcript or may be non-speech. Original recognized text retained.'
                invalid = ['Review audio at '+value+suffix for value in (
                    '00:00:07–00:00:04','00:60:00–01:01:00','01:59:59–02:00:01',
                    '00:00:00–00:00:01, 00:00:02–00:00:03, 00:00:04–00:00:05, 00:00:06–00:00:07',
                    '<img src=x onerror=alert(1)>')]
                invalid += [warning+'\n', warning+' extra', 'ordinary warning']
                assert page.evaluate('w=>qaHooks.audioReviewRegions(w)',invalid)==[]
                assert page.evaluate('w=>qaHooks.audioReviewRegions(w)',[warning, warning])==[
                    {'start':4,'end':7,'label':'00:00:04–00:00:07'},
                    {'start':244,'end':247,'label':'00:04:04–00:04:07'},
                    {'start':272,'end':285,'label':'00:04:32–00:04:45'}]
                assert page.evaluate('w=>qaHooks.audioReviewRegions(w).length',[warning+' More possible review areas are not listed.'])==3
                assert page.evaluate('w=>{const el=document.createElement("div");qaHooks.renderWarnings(el,w,()=>{});return el.querySelectorAll("button,img").length}',invalid)==0
                with media.open('rb') as stream:
                    response=client.post('/api/upload', files={'file':('owned.wav',stream,'audio/wav')}, data={'language':'en','consent':'true'})
                assert response.status_code==200,response.text
                job_id=response.json()['id']
                deadline=time.monotonic()+25
                while True:
                    job=client.get('/api/jobs/'+job_id).json()
                    if job['status']=='done':break
                    assert job['status']!='error' and time.monotonic()<deadline,job
                    time.sleep(.05)
                page.evaluate('job=>qaHooks.showResults(job)',job)
                result = page.locator('#result-warnings')
                pw.expect(result).to_contain_text(warning, timeout=25000)
                pw.expect(result.locator('button')).to_have_count(3)
                button(result, '00:04:32–00:04:45').click()
                editor = page.locator('#editor-warnings')
                pw.expect(page.get_by_label('Text of segment 35', exact=True)).to_be_focused()
                pw.expect(page.locator('#editor-page-label')).to_have_text('Segments 31–35 of 35')
                pw.expect(editor.get_by_role('status')).to_contain_text('Showing saved segment 35')
                # Local editor navigation must keep edits on every page, even
                # when the hinted time is in an uncovered gap.
                page.get_by_label('Text of segment 35', exact=True).fill('Unsaved corrected final words.')
                button(editor, '00:00:04–00:00:07').click()
                pw.expect(page.get_by_label('Text of segment 1', exact=True)).to_be_focused()
                pw.expect(editor.get_by_role('status')).to_contain_text('No saved segment covers the start of this hint; showing nearest segment 1')
                button(editor, '00:04:04–00:04:07').click()
                pw.expect(page.get_by_label('Text of segment 31', exact=True)).to_be_focused()
                button(editor, '00:04:32–00:04:45').click()
                pw.expect(page.get_by_label('Text of segment 35', exact=True)).to_have_value('Unsaved corrected final words.')
                page.locator('#editor-save').click()
                pw.expect(page.locator('#editor-message')).to_contain_text('Saved.')
                record, = client.get('/api/library').json()['items']
                saved_id = record['id']
                path = '/api/library/'+saved_id
                saved = client.get(path).json()
                corrected = [*rows[:-1], {**rows[-1], 'text':'Unsaved corrected final words.'}]
                assert saved['segments'] == corrected
                assert saved['processing_metadata']['warnings'] == [warning]
                with zipfile.ZipFile(io.BytesIO(client.get(path+'/download/zip').content)) as archive:
                    assert json.loads(archive.read('transcript.json'))['segments'] == corrected
                    assert json.loads(archive.read('transcript.json'))['processing_metadata']['warnings'] == [warning]
                # Verify saved-record binding: old result buttons must not
                # jump using a warning that has been removed in the library.
                with library._transaction() as db:
                    db.execute('UPDATE transcripts SET processing_metadata=? WHERE id=?', ('{}',saved_id))
                button(result, '00:04:32–00:04:45').click()
                pw.expect(page.locator('#editor-message')).to_contain_text('saved warning changed')
                pw.expect(page.locator('#editor-page-label')).to_have_text('Segments 1–30 of 35')
                pw.expect(editor).to_be_hidden()
                with library._transaction() as db:
                    db.execute('UPDATE transcripts SET processing_metadata=? WHERE id=?', (json.dumps(saved['processing_metadata']),saved_id))
                page.locator('#editor-close').click()
                page.locator('#tab-batch').click()
                page.locator('#batch-urls').fill('https://www.youtube.com/watch?v=ReviewPass1\nhttps://www.youtube.com/watch?v=ReviewFail1')
                page.locator('#mode').select_option('audio')
                page.locator('#consent').check()
                page.locator('#submit').click()
                pw.expect(page.locator('#batch-progress')).to_contain_text('2/2 completed', timeout=25000)
                success = page.locator('#batch-list .batch-item').filter(has_text='Owned batch recording')
                failure = page.locator('#batch-list .batch-item').filter(has_text='Controlled provider access failure')
                pw.expect(success.locator('.warnings button')).to_have_count(3)
                pw.expect(failure.locator('.warnings button')).to_have_count(0)
                button(success, '00:04:32–00:04:45').click()
                pw.expect(page.get_by_label('Text of segment 35', exact=True)).to_have_value(rows[-1]['text'])
                pw.expect(page.locator('#edit-title')).to_have_value('Owned batch recording')
                assert len(native_calls)==2 and all(not c['vad_filter'] and not c['word_timestamps'] for c in native_calls)
                page.locator('#editor-close').click()
            # Re-enter the ASGI lifespan with no live jobs or batches. Saved
            # transcript and batch history must still drive the exact warning.
            app.jobs.clear(); app.batches.clear()
            with TestClient(app.app) as client:
                load()
                page.locator('#tab-library').click()
                item=page.locator('#library-items .library-item').filter(has_text='owned.wav')
                item.get_by_role('button',name='Open / edit').click()
                button(editor, '00:04:32–00:04:45').click()
                pw.expect(page.get_by_label('Text of segment 35',exact=True)).to_have_value(corrected[-1]['text'])
                for width in (390,320):
                    page.set_viewport_size({'width':width,'height':800})
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                    pw.expect(editor.locator('button')).to_have_count(3)
                page.locator('#editor-close').click()
                page.locator('#saved-batches').get_by_role('button',name='View',exact=True).click()
                pw.expect(success.locator('.warnings button')).to_have_count(3)
                button(success, '00:04:32–00:04:45').click()
                pw.expect(page.get_by_label('Text of segment 35',exact=True)).to_be_focused()
                assert len(native_calls)==2, 'opening review context must not rerun inference'
                assert not errors
        finally:
            browser.close()
