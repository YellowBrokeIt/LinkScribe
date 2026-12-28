"""Exercise submission receipts and durable exports across real HTTP processes.

Provider and native model calls are controlled, not quality evidence.
"""
from contextlib import contextmanager
from copy import deepcopy
import io
from pathlib import Path
import socket
import subprocess
import sys
import threading
import time
import wave
import zipfile

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[1]
LINK = 'https://www.youtube.com/watch?v=QaSuccess01'
DENIED = 'https://www.youtube.com/watch?v=QaFailure01'
AUDIO_LINK = 'https://vimeo.com/12345671'
SEGMENTS = [dict(start=0.0, end=2.0, text='The proposed limit was 120 euros.'),
            dict(start=2.0, end=4.0, text='Correction: the approved limit is 90 euros.')]
GREEK = ['Το προτεινόμενο όριο ήταν 120 ευρώ.', 'Διόρθωση: το εγκεκριμένο όριο είναι 90 ευρώ.']
KEYS = {kind: str(i) * 32 for i, kind in enumerate(('upload', 'link', 'batch'), 1)}


def serve(root, portfile):
    sys.path.insert(0, str(ROOT))
    import app
    import library
    import uvicorn
    root = Path(root)
    app.DATA_DIR = root / 'jobs'
    library.DB_FILE = root / 'library.sqlite3'

    def record_call(kind):
        with (root / 'calls.log').open('a', encoding='utf-8') as stream:
            stream.write(kind + '\n')

    def captions(identifier, language):
        record_call(identifier)
        if identifier != 'QaSuccess01':
            raise app.ReadableError('Controlled provider access denied')
        return deepcopy(SEGMENTS), 'en'

    def check(path):
        with wave.open(str(path), 'rb') as audio:
            assert audio.getnframes() == 32000 and audio.getframerate() == 8000

    def recognize(path, language, model, **kwargs):
        check(path)
        record_call('upload' if path.name.startswith('input.') else 'link audio')
        return app.RecognitionResult(deepcopy(SEGMENTS), 'en')

    def translate(segments, target, **kwargs):
        assert target == 'el'
        return [{**s, 'text': text} for s, text in zip(segments, GREEK)]

    def summary(segments, **kwargs):
        return {'summary': 'The approved limit is 90 euros.',
                'key_points': ['The previous proposed limit was corrected.'],
                'chapters': [{'start': 0.0, 'title': 'Proposal'}, {'start': 2.0, 'title': 'Correction'}]}

    def download(identifier, source):
        assert source.url == AUDIO_LINK
        path = app.jobs[identifier].workdir / 'audio.wav'
        path.write_bytes(wav_fixture())
        record_call('download')
        return path, 'Owned audio fixture'

    app._download_source_audio = download
    app._captions = captions
    app._check_uploaded_duration = check
    app._recognize = recognize
    app.translate_segments = translate
    app.summarize_segments = summary
    if (root / 'crash-after-save').exists():
        save = library.save

        def save_then_pause(identifier, *args, **kwargs):
            save(identifier, *args, **kwargs)
            (root / 'committed').write_text(identifier, encoding='ascii')
            threading.Event().wait(60)
            raise AssertionError('Crash checkpoint was not terminated')

        library.save = save_then_pause
    with socket.socket() as listener:
        listener.bind(('127.0.0.1', 0))
        listener.listen()
        Path(portfile).write_text(str(listener.getsockname()[1]), encoding='ascii')
        uvicorn.Server(uvicorn.Config(app.app, log_level='warning')).run(sockets=[listener])


@contextmanager
def server(root, run):
    root.mkdir(parents=True, exist_ok=True)
    portfile = root / f'port-{run}'
    log = root / f'server-{run}.log'
    with log.open('wb') as stream:
        child = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), str(root), str(portfile)],
                                 cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT)
        try:
            deadline = time.monotonic() + 15
            with httpx.Client(trust_env=False, timeout=5) as client:
                while time.monotonic() < deadline:
                    assert child.poll() is None, log.read_text(errors='replace')
                    if portfile.exists():
                        try:
                            client.base_url = f'http://127.0.0.1:{int(portfile.read_text())}'
                            if client.get('/health').json()['service'] == 'LinkScribe':
                                break
                        except (httpx.HTTPError, ValueError, KeyError):
                            pass
                    time.sleep(.05)
                else:
                    raise AssertionError(log.read_text(errors='replace'))
                yield client, child
        finally:
            if child.poll() is None:
                child.terminate()
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait(timeout=5)


def ok(response):
    assert response.status_code == 200, (response.request.url, response.text)
    return response


def wait_done(client, path):
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        status = ok(client.get(path)).json()
        if status['status'] in {'done', 'error'}:
            assert status['status'] == 'done', status
            return status
        time.sleep(.05)
    raise AssertionError(f'Job did not finish: {path}')


def wav_fixture():
    audio = io.BytesIO()
    with wave.open(audio, 'wb') as output:
        output.setparams((1, 2, 8000, 32000, 'NONE', 'not compressed'))
        output.writeframes(b'\0' * 64000)
    return audio.getvalue()


def submit(client, kind, audio_link=False):
    data = dict(consent='true', target_language='el', summary='true', highlights='true')
    headers = {'X-LinkScribe-Submission-Key': KEYS[kind]}
    if kind == 'upload':
        return client.post('/api/upload', data=data, headers=headers,
                           files={'file': ('owned.wav', wav_fixture(), 'audio/wav')})
    if audio_link:
        assert kind == 'link'
        return client.post('/api/link', data={**data, 'mode': 'audio', 'url': AUDIO_LINK}, headers=headers)
    data['mode'] = 'captions'
    data['url' if kind == 'link' else 'urls'] = LINK if kind == 'link' else LINK + '\n' + DENIED
    return client.post('/api/' + kind, data=data, headers=headers)


def members(response):
    with zipfile.ZipFile(io.BytesIO(ok(response).content)) as archive:
        assert archive.testzip() is None
        return {name: archive.read(name) for name in archive.namelist()}


def test_receipt_recovery_over_real_http(tmp_path):
    source = tmp_path / 'source'
    identifiers = {}
    with server(source, 1) as (client, first):
        for kind in KEYS:
            # Discard the submission response body, as after a lost acknowledgement.
            ok(submit(client, kind))
            receipt = ok(client.get('/api/submissions/' + KEYS[kind]))
            assert receipt.headers['cache-control'] == 'no-store'
            assert receipt.json()['kind'] == kind
            identifiers[kind] = receipt.json()['id']
            assert submit(client, kind).status_code == 409
        for kind in ('upload', 'link'):
            wait_done(client, '/api/jobs/' + identifiers[kind])
        batchpath = '/api/batches/' + identifiers['batch']
        batch = wait_done(client, batchpath)
        assert batch['failed_sources'] == [DENIED]
        ids = [identifiers['upload'], identifiers['link'], batch['jobs'][0]['library_id']]
        assert len(set(ids)) == 3
        paths = ['/api/library/' + identifier for identifier in ids]
        for path in paths:
            record = ok(client.get(path)).json()
            assert record['translations']['el'][1]['text'] == GREEK[1]
            assert record['summary']['chapters'][1]['start'] == 2
            assert record['highlights']
        record = ok(client.get(paths[0])).json()
        updated = ok(client.post(paths[0] + '/generate/en', params={'expected_updated_at': record['updated_at']})).json()
        assert set(updated['translations']) == {'en', 'el'}
        assert ok(client.put(paths[0], json=dict(title='Edited meeting', segments=updated['segments'],
                                               expected_updated_at=updated['updated_at']))).json()['source_changed'] is False
        assert client.put(paths[0], json=dict(title='Stale title', segments=updated['segments'],
                                            expected_updated_at=record['updated_at'])).status_code == 409
        records = {path: ok(client.get(path)).json() for path in paths}
        exports = {path: members(client.get(path + '/download/zip')) for path in paths}
        batchzip = members(client.get(batchpath + '/download'))
        backup = ok(client.get('/api/library/backup')).content
        assert not list((source / 'jobs').glob('*/input.*'))
    with server(source, 2) as (client, second):
        assert second.pid != first.pid
        for kind, identifier in identifiers.items():
            assert ok(client.get('/api/submissions/' + KEYS[kind])).json() == {'kind': kind, 'id': identifier}
            assert submit(client, kind).status_code == 409
        assert members(client.get(batchpath + '/download')) == batchzip
        assert ok(client.get(batchpath)).json()['failed_sources'] == [DENIED]
        found = ok(client.get('/api/library', params={'q': 'εγκεκριμενο οριο'})).json()['items']
        assert {item['id'] for item in found} == set(ids)
        for path in paths:
            assert ok(client.get(path)).json() == records[path]
            assert members(client.get(path + '/download/zip')) == exports[path]
    assert sorted((source / 'calls.log').read_text().splitlines()) == sorted(['upload', 'QaSuccess01', 'QaSuccess01', 'QaFailure01'])
    with server(tmp_path / 'restored', 3) as (client, third):
        assert third.pid not in (first.pid, second.pid)
        for imported in (3, 0):
            result = ok(client.post('/api/library/restore', files={'file': ('backup.zip', backup)})).json()
            assert result['imported'] == imported and result['already_present'] == 3 - imported
        for path in paths:
            assert ok(client.get(path)).json() == records[path]
            assert members(client.get(path + '/download/zip')) == exports[path]
        for key in KEYS.values():
            assert client.get('/api/submissions/' + key).status_code == 404


@pytest.mark.parametrize('kind, filename, calls', [('upload', 'input.wav', ['upload']),
                                                   ('link', 'audio.wav', ['download', 'link audio'])])
def test_saved_media_is_cleaned_after_hard_restart(tmp_path, kind, filename, calls):
    root = tmp_path / 'crash'
    root.mkdir()
    marker = root / 'crash-after-save'
    marker.touch()
    with server(root, 1) as (client, child):
        identifier = ok(submit(client, kind, audio_link=kind == 'link')).json()['id']
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if (root / 'committed').exists() and (root / 'committed').read_text() == identifier:
                break
            assert child.poll() is None
            time.sleep(.05)
        else:
            raise AssertionError('Save-before-cleanup checkpoint not reached')
        child.kill()
        child.wait(timeout=5)
    marker.unlink()
    workdir = root / 'jobs' / identifier
    assert (workdir / filename).exists()
    retained = workdir / 'retained.txt'
    retained.write_text('Do not remove exports.')
    with server(root, 2) as (client, restarted):
        assert restarted.pid != child.pid
        assert ok(client.get('/api/submissions/' + KEYS[kind])).json()['id'] == identifier
        record = ok(client.get('/api/library/' + identifier)).json()
        assert record['segments'] == SEGMENTS
        assert members(client.get('/api/library/' + identifier + '/download/zip'))
        assert not (workdir / filename).exists(), 'Committed media was left behind on restart'
        assert retained.read_text() == 'Do not remove exports.'
        assert submit(client, kind, audio_link=kind == 'link').status_code == 409
    assert (root / 'calls.log').read_text().splitlines() == calls


def test_cleanup_admission_and_preservation(tmp_path, monkeypatch):
    import app
    import batch_store
    import library
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    directories = {}
    cases = ['saved', 'unsaved', 'damaged', 'no_receipt', 'batch', 'bad_key', 'nul_key', 'blocked', 'live', 'conflicting']
    for i, case in enumerate(cases, 1):
        identifier = f'{i:032x}'
        directory = app.DATA_DIR / identifier
        directory.mkdir(parents=True)
        (directory / 'input.wav').write_bytes(b'owned temporary audio')
        (directory / 'retained.txt').write_text('Keep')
        directories[case] = directory
        if case != 'unsaved':
            library.save(identifier, LINK, 'Saved', 'en', 'local_audio_ai', deepcopy(SEGMENTS))
        if case != 'no_receipt':
            key = 'invalid' if case == 'bad_key' else f'{i + 100:032x}'
            if case == 'nul_key':
                key += '\0hidden'
            assert library.reserve_submission(key, 'upload', identifier)
        if case == 'damaged':
            with library._transaction() as db:
                db.execute("UPDATE transcripts SET segments='[[]]' WHERE id=?", (identifier,))
        if case == 'batch':
            batch_store.create('f' * 32, [dict(id=identifier, source=LINK, title='Batch')], {})
        if case == 'conflicting':
            assert library.reserve_submission('e' * 32, 'batch', identifier)
        if case == 'blocked':
            (directory / 'audio.blocked').mkdir()
        if case == 'live':
            app.jobs[identifier] = app.Job(id=identifier, workdir=directory, source=LINK)
    unknown = app.DATA_DIR / 'unrelated'
    unknown.mkdir()
    (unknown / 'input.wav').write_bytes(b'unknown')
    app._restore_saved_standalone_media()
    for case, directory in directories.items():
        assert (directory / 'input.wav').exists() == (case not in {'saved', 'blocked'}), case
        assert (directory / 'retained.txt').read_text() == 'Keep'
    assert (unknown / 'input.wav').read_bytes() == b'unknown'
    blocked = directories['blocked']
    assert (blocked / 'audio.blocked').is_dir()
    record = library.get(blocked.name)
    warnings = record['processing_metadata']['warnings']
    assert len(warnings) == 1 and 'temporary media' in warnings[0]
    app._restore_saved_standalone_media()
    assert library.get(blocked.name) == record  # no duplicate warning or revision


def test_cleanup_does_not_follow_replaced_job_directory(tmp_path, monkeypatch):
    import app
    import library
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    app.DATA_DIR.mkdir()
    other = tmp_path / 'other'
    other.mkdir()
    media = other / 'input.wav'
    media.write_bytes(b'not LinkScribe media')
    identifier = 'a' * 32
    try:
        (app.DATA_DIR / identifier).symlink_to(other, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip('Creating directory symlinks is not permitted')
    library.save(identifier, LINK, 'Saved', 'en', 'local_audio_ai', deepcopy(SEGMENTS))
    assert library.reserve_submission('b' * 32, 'link', identifier)
    app._restore_saved_standalone_media()
    assert media.read_bytes() == b'not LinkScribe media'
    assert (app.DATA_DIR / identifier).is_symlink()
    assert 'temporary media' in library.get(identifier)['processing_metadata']['warnings'][0]


if __name__ == '__main__':
    serve(*sys.argv[1:])
