"""Audio advisory review through real HTTP and distinct app processes.

Owned synthetic waveform and controlled recognition/provider boundaries only.
The HTTP test runs without Chromium; explicit executable enables browser test.
"""
from contextlib import contextmanager
import io
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time
from types import SimpleNamespace
import wave
import zipfile

import numpy as np
import pytest
import httpx

ROOT = Path(__file__).resolve().parents[1]
RATE = 16000
WARNING = ('Review audio at 00:00:04–00:00:07, 00:04:04–00:04:07, 00:04:32–00:04:45: '
           'sound may be missing from the transcript or may be non-speech. Original recognized text retained.')
LABELS = ('00:00:04–00:00:07', '00:04:04–00:04:07', '00:04:32–00:04:45')
CORRECTION = 'Corrected final words from the original recording.'


def fixture(path):
    raw = np.zeros(290 * RATE, dtype='<i2')
    rows = []
    for i in range(35):
        start = i * 8
        text = 'These five words are repeated.' if i in (0, 34) else f'Owned segment number {i+1}.'
        rows.append(dict(start=float(start), end=float(start + (13 if i == 34 else 2.5)), text=text))
        raw[start*RATE:int((start+2.5)*RATE)] = 100
    for a, b in [(4, 6.5), (244, 246.5), (280, 283)]:
        raw[int(a*RATE):int(b*RATE)] = 100
    with wave.open(str(path), 'wb') as stream:
        stream.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
        stream.writeframes(raw.tobytes())
    return rows, raw.astype(np.float32)/32768


def serve(root, port):
    sys.path.insert(0, str(ROOT))
    import app
    import library
    import uvicorn
    from asr_coverage_review import review_warning

    media = root/'owned.wav'
    rows, audio = fixture(media)
    assert review_warning(audio, rows) == WARNING
    app.DATA_DIR = root/'jobs'
    app.DATA_DIR.mkdir(exist_ok=True)
    library.DB_FILE = root/'library.sqlite3'

    def decode(path, sampling_rate=RATE):
        with wave.open(str(path), 'rb') as stream:
            assert (stream.getnchannels(), stream.getsampwidth(), stream.getframerate()) == (1, 2, sampling_rate)
            return np.frombuffer(stream.readframes(stream.getnframes()), dtype='<i2').astype(np.float32)/32768

    def duration(path):
        assert len(decode(path)) <= 7200*RATE

    def transcribe(value, **options):
        assert np.array_equal(value, audio)
        assert not options['vad_filter'] and not options['word_timestamps']
        with (root/'recognition-calls').open('a') as log:
            log.write(f'{os.getpid()}\n')
        return iter(SimpleNamespace(**s, no_speech_prob=.1) for s in rows), SimpleNamespace(language='en')

    def download(job_id, source):
        if source.video_id == 'ReviewFail1':
            raise app.ReadableError('Controlled provider access failure')
        path = app.jobs[job_id].workdir/'input.wav'
        shutil.copyfile(media, path)
        return path, 'Owned batch recording'

    app._decode_bounded_audio = decode
    app._check_uploaded_duration = duration
    app._whisper_model = lambda _: SimpleNamespace(transcribe=transcribe)
    app._download_source_audio = download
    with socket.socket() as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(('127.0.0.1', port))
        sock.listen(128)
        (root/'port').write_text(str(sock.getsockname()[1]))
        uvicorn.Server(uvicorn.Config(app.app, log_level='warning')).run(sockets=[sock])


@contextmanager
def running(root, *, browser=False):
    port = root/'port'
    port.unlink(missing_ok=True)
    log_path = root/f'server-{time.time_ns()}.log'
    with log_path.open('w+') as log, httpx.Client(trust_env=False, timeout=5) as client:
        process = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), '--serve', str(root), '8765' if browser else '0'],
                                   cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
        try:
            deadline = time.monotonic()+30
            while time.monotonic()<deadline and process.poll() is None:
                if port.exists():
                    url = 'http://127.0.0.1:'+port.read_text()
                    try:
                        if client.get(url+'/').status_code == 200:
                            break
                    except httpx.TransportError:
                        pass
                time.sleep(.1)
            else:
                raise AssertionError('App did not start: '+log_path.read_text())
            yield url, process.pid, client
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)


def done(client, url, identifier):
    deadline = time.monotonic()+30
    while time.monotonic()<deadline:
        response = client.get(url+'/api/jobs/'+identifier)
        response.raise_for_status()
        job = response.json()
        if job['status']=='done':
            return job
        assert job['status']!='error', job
        time.sleep(.1)
    pytest.fail('Controlled upload did not finish')


def saved(client, url, identifier):
    response = client.get(url+'/api/library/'+identifier)
    response.raise_for_status()
    return response.json()


def check_zip(client, url, identifier, expected):
    response = client.get(url+'/api/library/'+identifier+'/download/zip')
    response.raise_for_status()
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        transcript = json.loads(archive.read('transcript.json'))
    assert transcript['segments'] == expected
    assert transcript['processing_metadata']['warnings'] == [WARNING]


def test_advisory_http_upload_restart(tmp_path):
    with running(tmp_path) as (url, first_pid, client):
        with (tmp_path/'owned.wav').open('rb') as stream:
            response = client.post(url+'/api/upload', files={'file':('owned.wav',stream,'audio/wav')},
                                   data={'language':'en','consent':'true'}, timeout=30)
        response.raise_for_status()
        job = done(client, url, response.json()['id'])
        identifier = job['library_id']
        original = saved(client,url,identifier)
        assert original['processing_metadata']['warnings'] == [WARNING]
        check_zip(client,url,identifier,original['segments'])
        edited = [*original['segments'][:-1], {**original['segments'][-1], 'text':CORRECTION}]
        response = client.put(url+'/api/library/'+identifier, json={'title':original['title'],
                              'expected_updated_at':original['updated_at'], 'segments':edited})
        response.raise_for_status()
        original = saved(client,url,identifier)
        assert original['segments']==edited
        assert [x['id'] for x in client.get(url+'/api/library',params={'q':CORRECTION}).json()['items']]==[identifier]
        check_zip(client,url,identifier,edited)
        response = client.post(url+'/api/batch',data={'urls':'https://www.youtube.com/watch?v=ReviewPass1\nhttps://www.youtube.com/watch?v=ReviewFail1',
                                                      'mode':'audio','language':'en','consent':'true'})
        response.raise_for_status()
        batch_id = response.json()['id']
        deadline = time.monotonic()+30
        while time.monotonic()<deadline:
            batch = client.get(url+'/api/batches/'+batch_id).json()
            if batch['status']=='done':
                break
            assert batch['status']!='error', batch
            time.sleep(.1)
        else:
            pytest.fail('Controlled mixed batch did not finish')
        assert (batch['completed'],batch['failed'],batch['with_warnings'])==(2,1,1)
        success, failure = batch['jobs']
        assert success['warnings']==[WARNING] and success['status']=='done'
        assert failure['status']=='error' and 'Controlled provider access failure' in failure['error']
        batch_record = saved(client,url,success['library_id'])
        batch_zip = client.get(url+'/api/batches/'+batch_id+'/download')
        batch_zip.raise_for_status()
        backup = client.get(url+'/api/library/backup')
        backup.raise_for_status()
    with running(tmp_path) as (url, second_pid, client):
        assert first_pid != second_pid
        assert saved(client,url,identifier) == original
        check_zip(client,url,identifier,original['segments'])
        restored = client.get(url+'/api/batches/'+batch_id).json()
        assert (restored['completed'],restored['failed'],restored['with_warnings'])==(2,1,1)
        assert restored['jobs'][0]['warnings']==[WARNING]
        assert saved(client,url,success['library_id'])==batch_record
        restarted_zip = client.get(url+'/api/batches/'+batch_id+'/download')
        restarted_zip.raise_for_status()
        with zipfile.ZipFile(io.BytesIO(batch_zip.content)) as before, zipfile.ZipFile(io.BytesIO(restarted_zip.content)) as after:
            assert before.namelist()==after.namelist()
            for name in before.namelist():
                assert before.read(name)==after.read(name), name
        assert (tmp_path/'recognition-calls').read_text().splitlines() == [str(first_pid)]*2
    new_root = tmp_path/'restored'
    new_root.mkdir()
    with running(new_root) as (url, _, client):
        response = client.post(url+'/api/library/restore',files={'file':('backup.zip',backup.content,'application/zip')})
        response.raise_for_status()
        assert saved(client,url,identifier)==original
        assert saved(client,url,success['library_id'])==batch_record
        check_zip(client,url,identifier,original['segments'])
        assert not (new_root/'recognition-calls').exists()


@pytest.mark.skipif(not os.environ.get('LINKSCRIBE_BROWSER_EXECUTABLE'), reason='Explicit browser executable required')
def test_advisory_browser_http(tmp_path):
    from playwright.sync_api import sync_playwright, expect
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ['LINKSCRIBE_BROWSER_EXECUTABLE'], args=['--no-sandbox'])
        page = browser.new_page(viewport={'width':1440,'height':900})
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        def button(target, label):
            return target.get_by_role('button', name='Transcript context · '+label, exact=True)
        def row(index):
            return page.get_by_label(f'Text of segment {index}', exact=True)
        editor = page.locator('#editor-warnings')
        try:
            with running(tmp_path, browser=True) as (url, first_pid, client):
                page.goto(url, wait_until='domcontentloaded')
                page.locator('#tab-upload').click()
                page.locator('#file').set_input_files(tmp_path/'owned.wav')
                page.locator('#language').select_option('en')
                page.locator('#consent').check()
                with page.expect_response(lambda r: r.url.endswith('/api/upload') and r.request.method=='POST') as sent:
                    page.locator('#submit').click()
                assert sent.value.status==200, sent.value.text()
                job = done(client,url,sent.value.json()['id'])
                identifier = job['library_id']
                result = page.locator('#result-warnings')
                expect(result).to_contain_text(WARNING, timeout=30000)
                expect(result.locator('button')).to_have_count(3)
                button(result,LABELS[2]).click()
                expect(row(35)).to_be_focused()
                row(35).fill(CORRECTION)
                button(editor,LABELS[0]).click()
                expect(row(1)).to_be_focused()
                expect(editor.get_by_role('status')).to_contain_text('nearest segment 1')
                button(editor,LABELS[1]).click()
                expect(row(31)).to_be_focused()
                button(editor,LABELS[2]).click()
                expect(row(35)).to_have_value(CORRECTION)
                page.locator('#editor-save').click()
                expect(page.locator('#editor-message')).to_contain_text('Saved.')
                original = saved(client,url,identifier)
                assert original['segments'][-1]['text']==CORRECTION
                check_zip(client,url,identifier,original['segments'])
                page.locator('#editor-close').click()
                page.locator('#tab-batch').click()
                page.locator('#batch-urls').fill('https://www.youtube.com/watch?v=ReviewPass1\nhttps://www.youtube.com/watch?v=ReviewFail1')
                page.locator('#mode').select_option('audio')
                page.locator('#consent').check()
                page.locator('#submit').click()
                expect(page.locator('#batch-progress')).to_contain_text('2/2 completed', timeout=30000)
                success = page.locator('#batch-list .batch-item').filter(has_text='Owned batch recording')
                failure = page.locator('#batch-list .batch-item').filter(has_text='Controlled provider access failure')
                expect(success.locator('.warnings button')).to_have_count(3)
                expect(failure.locator('.warnings button')).to_have_count(0)
                button(success,LABELS[2]).click()
                expect(row(35)).to_be_focused()
                expect(page.locator('#edit-title')).to_have_value('Owned batch recording')
            with running(tmp_path, browser=True) as (url, second_pid, client):
                assert first_pid != second_pid
                page.goto(url, wait_until='domcontentloaded')
                page.locator('#tab-library').click()
                page.locator('#library-items .library-item').filter(has_text='owned.wav').get_by_role('button',name='Open / edit').click()
                button(editor,LABELS[2]).click()
                expect(row(35)).to_have_value(CORRECTION)
                for width in (390,320):
                    page.set_viewport_size({'width':width,'height':800})
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                    expect(editor.locator('button')).to_have_count(3)
                page.locator('#editor-close').click()
                page.locator('#saved-batches').get_by_role('button',name='View',exact=True).click()
                button(success,LABELS[2]).click()
                expect(row(35)).to_be_focused()
                assert saved(client,url,identifier)==original
                assert (tmp_path/'recognition-calls').read_text().splitlines()==[str(first_pid)]*2
                assert not errors
        finally:
            browser.close()


if __name__ == '__main__':
    assert len(sys.argv)==4 and sys.argv[1]=='--serve'
    serve(Path(sys.argv[2]), int(sys.argv[3]))
