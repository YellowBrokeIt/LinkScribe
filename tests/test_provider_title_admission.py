"""Optional provider titles must not abort an otherwise usable transcript/batch."""
import io
import json
import zipfile

import pytest
from fastapi.testclient import TestClient

import app
import batch_store
import library
import library_backup
from test_provider_metadata_reuse import install_downloader
from sources import parse_source

FIRST = 'https://www.dailymotion.com/video/xbvubxi'
SECOND = 'https://www.dailymotion.com/video/x123456'
SEGMENTS = [{'start': 0, 'end': 2, 'text': 'Καλημέρα από τη συνάντηση.'}]


@pytest.mark.parametrize('title, expected', [
    (None, 'dailymotion video'), ('', 'dailymotion video'),
    (' \t\n', 'dailymotion video'), (' ' * 180 + 'Title', 'dailymotion video'),
    ('Broken \ud800 title', 'dailymotion video'), (['not a title'], 'dailymotion video'),
    ({'token': 'not-display-data'}, 'dailymotion video'), (17, 'dailymotion video'),
    ('  Ελληνικός τίτλος  ', '  Ελληνικός τίτλος  '), ('A' * 181, 'A' * 180),
])
def test_optional_title_admission(tmp_path, monkeypatch, title, expected):
    source = parse_source(FIRST)
    job = app.Job('a' * 32, tmp_path, source.url)
    monkeypatch.setattr(app, 'jobs', {job.id: job})
    info = {'id': source.video_id, 'duration': 2, 'title': title}
    state = install_downloader(monkeypatch, info)
    path, actual = app._download_source_audio(job.id, source)
    assert actual == expected
    assert path.read_bytes() == b'owned media'
    assert state['calls'] == [('extract', source.url, False), ('download_validated', info, True)]
    assert info['title'] is title  # no rewrite of the validated extractor object


@pytest.mark.parametrize('bad_title', ['Broken \ud800 title', ' \t\n'])
def test_bad_optional_title_does_not_break_batch_or_backup(tmp_path, monkeypatch, bad_title):
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    queued = []
    monkeypatch.setattr(app.pool, 'submit', lambda fn, *args: queued.append((fn, args)))
    calls = []
    # Exercise the real metadata admission, worker, export, SQLite and batch
    # acknowledgement. Only external extractor/transport and ASR are faked.
    original_download = app._download_source_audio
    def download(job_id, source):
        title = bad_title if source.url == FIRST else 'Δεύτερη εγγραφή'
        info = {'id': source.video_id, 'title': title, 'duration': 2}
        state = install_downloader(monkeypatch, info)
        result = original_download(job_id, source)
        calls.extend(state['calls'])
        return result
    monkeypatch.setattr(app, '_download_source_audio', download)
    monkeypatch.setattr(app, '_recognize', lambda *_a, **_kw: app.RecognitionResult(SEGMENTS, 'el'))
    with TestClient(app.app) as client:
        response = client.post('/api/batch', data={'urls': FIRST + '\n' + SECOND,
            'mode': 'audio', 'consent': 'true'})
        assert response.status_code == 200
        bid = response.json()['id']
        fn, args = queued.pop()
        fn(*args)
        durable = batch_store.get(bid)
        assert durable['status'] == 'done'
        assert [x['status'] for x in durable['jobs']] == ['done', 'done']
        assert [x['title'] for x in durable['jobs']] == ['dailymotion video', 'Δεύτερη εγγραφή']
        assert len(calls) == 4
        ids = [x['id'] for x in durable['jobs']]
        for identifier in ids:
            record = library.get(identifier)
            assert record['segments'] == SEGMENTS
            assert client.get(f'/api/library/{identifier}/download/json').status_code == 200
        before = client.get(f'/api/batches/{bid}/download').content
        with zipfile.ZipFile(io.BytesIO(before)) as z:
            report = json.loads(z.read('batch-report.json'))
            assert report['completed'] == 2 and report['failed'] == 0
            assert len([n for n in z.namelist() if n.endswith('/transcript.txt')]) == 2
        saved = [library.get(i) for i in ids]
        backup, count = library_backup.make_backup()
        assert count == 2
        # Drop process-local state, then exercise the durable API again.
        app.jobs.clear(); app.batches.clear()
        assert client.get(f'/api/batches/{bid}').json()['failed'] == 0
        with zipfile.ZipFile(io.BytesIO(client.get(f'/api/batches/{bid}/download').content)) as z:
            with zipfile.ZipFile(io.BytesIO(before)) as expected:
                assert {n: z.read(n) for n in z.namelist()} == {n: expected.read(n) for n in expected.namelist()}
        monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'restored.sqlite3')
        assert library_backup.restore_backup(backup)['imported'] == 2
        assert [library.get(i) for i in ids] == saved
