"""Retained provider failures must be actionable without exposing raw diagnostics."""
import io
import json
import zipfile

import pytest
from fastapi.testclient import TestClient

import app
import batch_store
import library
from sources import parse_source
from test_provider_metadata_reuse import install_downloader


# Actual exact-head b213c2d live-source artifact 15808752736, four failed
# individual acquisitions. The long extractor advice is not a public message.
CASES = [
    ('https://www.youtube.com/watch?v=HOfdboHvshg',
     'ERROR: [youtube] HOfdboHvshg: Video unavailable. This content isn’t available.',
     'YouTube reported that this video is unavailable'),
    ('https://www.youtube.com/watch?v=WwHux5QZfC8',
     'ERROR: [youtube] WwHux5QZfC8: Video unavailable. This content isn’t available.',
     'YouTube reported that this video is unavailable'),
    ('https://vimeo.com/11721242',
     'ERROR: [vimeo] 11721242: The web client only works when logged-in. Use --cookies, --cookies-from-browser, --username and --password, --netrc-cmd, or --netrc (vimeo) to provide account credentials. See  https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-dlp  for how to manually pass cookies',
     'Vimeo requires sign-in'),
    ('https://www.dailymotion.com/video/xbvubxi',
     'ERROR: [dailymotion] xbvubxi: No video formats found!; please report this issue on  https://github.com/yt-dlp/yt-dlp/issues?q= , filling out the appropriate issue template. Confirm you are on the latest version using  yt-dlp -U',
     'Dailymotion returned no downloadable video formats'),
    ('https://www.youtube.com/watch?v=HOfdboHvshg',
     'ERROR: [youtube] HOfdboHvshg: Sign in to confirm you’re not a bot. This helps protect our community. Use --cookies-from-browser or --cookies for the authentication.',
     'YouTube requires sign-in verification'),
    ('https://www.youtube.com/watch?v=R6MlUcmOul8',
     'ERROR: [youtube] R6MlUcmOul8: Failed to extract any player response; please report this issue on  https://github.com/yt-dlp/yt-dlp/issues?q= .',
     'YouTube did not return an extractable player response'),
    ('https://player.vimeo.com/video/19934655',
     'ERROR: [vimeo] 19934655: Unable to download webpage: HTTP Error 401: Unauthorized (caused by <HTTPError 401: Unauthorized>)',
     'Vimeo denied access to this video route'),
]


@pytest.mark.parametrize('url,diagnostic,message', CASES)
def test_retained_provider_failure(tmp_path, monkeypatch, url, diagnostic, message):
    source = parse_source(url)
    job = app.Job('a' * 32, tmp_path, source.url)
    monkeypatch.setattr(app, 'jobs', {job.id: job})
    monkeypatch.setattr(app, 'yt_dlp_js_options', lambda: {})
    failure = RuntimeError(diagnostic)
    state = install_downloader(monkeypatch, None, failure_stage='metadata', failure=failure)
    with pytest.raises(app.ReadableError, match=message) as caught:
        app._download_source_audio(job.id, source)
    assert caught.value.__cause__ is failure
    assert 'upload media you are allowed to use' in str(caught.value)
    assert '--cookies' not in str(caught.value) and 'https://' not in str(caught.value)
    assert state['calls'] == [('extract', source.url, False)] and state['exited']
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize('diagnostic', [
    'ERROR: [vimeo] 999: The web client only works when logged-in.',
    'ERROR: [youtube] HOfdboHvshg: Video unavailable.',
    'Owned transport error: Video unavailable. password=private-secret',
    'ERROR: [vimeo] 11721242: HTTP Error 403: Forbidden (private-secret)',
    'ERROR: [vimeo] 11721242: unfamiliar diagnostic private-secret',
])
def test_unrecognized_or_other_video_errors_remain_generic(tmp_path, monkeypatch, diagnostic):
    source = parse_source('https://vimeo.com/11721242')
    job = app.Job('a' * 32, tmp_path, source.url)
    monkeypatch.setattr(app, 'jobs', {job.id: job})
    install_downloader(monkeypatch, None, failure_stage='metadata', failure=RuntimeError(diagnostic))
    with pytest.raises(app.ReadableError, match='Video audio could not be accessed') as caught:
        app._download_source_audio(job.id, source)
    assert 'private-secret' not in str(caught.value)


def test_batch_access_failure_survives_reload_and_export(tmp_path, monkeypatch):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    # Use the actual application worker, with only external acquisition and
    # recognition replaced by controlled fixtures. No provider is contacted.
    first, diagnostic, message = CASES[2]
    second = 'https://vimeo.com/12345672'
    actual = app._download_source_audio
    calls = []
    def acquire(job_id, source):
        calls.append(source.url)
        if source.url == first:
            install_downloader(monkeypatch, None, failure_stage='metadata', failure=RuntimeError(diagnostic))
        else:
            install_downloader(monkeypatch, {'title': 'Owned recording', 'duration': 1})
        return actual(job_id, source)
    monkeypatch.setattr(app, '_download_source_audio', acquire)
    from types import SimpleNamespace
    monkeypatch.setattr(app, '_recognize', lambda *args, **kwargs: SimpleNamespace(
        segments=[{'start': 0, 'end': 1, 'text': 'Owned transcript.'}], language='en'))
    # Save the controlled recognition through the normal application export path.
    monkeypatch.setattr(app, '_enhance_and_save', lambda job_id, segments, language, method, *args, **kwargs:
                        app._write_exports(job_id, segments, language, method))
    monkeypatch.setattr(app.pool, 'submit', lambda fn, *args: fn(*args))
    client = TestClient(app.app)
    response = client.post('/api/batch', data={'urls': first + '\n' + second, 'consent': 'true', 'mode': 'audio'})
    assert response.status_code == 200, response.text
    batch_id = response.json()['id']
    assert calls == [first, second]
    stored = batch_store.get(batch_id)
    assert stored['jobs'][0]['status'] == 'error' and message in stored['jobs'][0]['error']
    assert stored['jobs'][1]['status'] == 'done'
    assert not list(app.jobs[stored['jobs'][1]['id']].workdir.glob('audio.*'))
    app.jobs.clear(); app.batches.clear()
    with TestClient(app.app) as restarted:
        status = restarted.get(f'/api/batches/{batch_id}').json()
        assert status['failed'] == 1 and status['completed'] == 2
        assert message in status['jobs'][0]['error']
        with zipfile.ZipFile(io.BytesIO(restarted.get(f'/api/batches/{batch_id}/download').content)) as archive:
            report = json.loads(archive.read('batch-report.json'))
            assert message in json.dumps(report)
            assert '--cookies' not in json.dumps(report)
            assert any(n.endswith('/transcript.txt') for n in archive.namelist())
    assert calls == [first, second]
