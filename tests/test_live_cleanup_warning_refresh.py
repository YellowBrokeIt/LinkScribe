"""Keep live-only cleanup diagnostics distinct from saved revision warnings."""
from concurrent.futures import ThreadPoolExecutor
import io
import json
import zipfile

import pytest
from fastapi.testclient import TestClient

import app
import library

FIRST = 'https://vimeo.com/12345671'
SECOND = 'https://vimeo.com/12345672'
SEGMENTS = [{'start': 0.0, 'end': 1.0, 'text': 'Original\x00 speech.'},
            {'start': 1.0, 'end': 2.0, 'text': 'Second statement.'}]


@pytest.mark.parametrize('kind', ['upload', 'link', 'batch'])
@pytest.mark.parametrize('action', ['rename', 'edit', 'highlights', 'generate'])
@pytest.mark.parametrize('persist', [False, True])
def test_refresh_retains_live_cleanup_diagnostics(monkeypatch, tmp_path, kind, action, persist):
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    processed = []

    def process(job_id, *args):
        processed.append(job_id)
        app._write_exports(job_id, SEGMENTS, 'en', 'local_audio_ai',
                           processing_metadata={'warnings': ['Prior warning.']})
        if len(processed) != 1:
            return
        job = app.jobs[job_id]
        # Real unlink failure, rather than a mocked warning string.
        (job.workdir / 'audio.blocked').mkdir()
        (job.workdir / 'audio.extra').write_bytes(b'can remove')
        if not persist:
            with library._transaction() as db:
                db.execute("""CREATE TRIGGER reject_cleanup_warning BEFORE UPDATE OF processing_metadata
                            ON transcripts BEGIN SELECT RAISE(ABORT, 'private database details'); END""")

    monkeypatch.setattr(app, '_process_upload', process)
    monkeypatch.setattr(app, '_process_link', process)
    with ThreadPoolExecutor(max_workers=1) as worker, TestClient(app.app) as site:
        monkeypatch.setattr(app, 'pool', worker)
        if kind == 'upload':
            response = site.post('/api/upload', files={'file': ('owned.wav', b'owned media')},
                                 data={'consent': 'true'})
        elif kind == 'link':
            response = site.post('/api/link', data={'url': FIRST, 'mode': 'audio', 'consent': 'true'})
        else:
            response = site.post('/api/batch', data={'urls': FIRST + '\n' + SECOND,
                                 'mode': 'audio', 'consent': 'true'})
        assert response.status_code == 200, response.text
        identifier = response.json()['id']
        worker.submit(lambda: None).result(timeout=10)
        first = processed[0]
        path = f'/api/library/{first}'
        status = site.get(f'/api/jobs/{first}').json()
        assert status['status'] == 'done'
        cleanup = next(w for w in status['warnings'] if 'temporary media could not be removed' in w.lower())
        notices = [w for w in status['warnings'] if 'could not be saved' in w.lower()]
        assert len(notices) == (0 if persist else 1)
        assert not (app.DATA_DIR / first / 'audio.extra').exists()
        if not persist:
            with library._transaction() as db:
                db.execute('DROP TRIGGER reject_cleanup_warning')
        record = site.get(path).json()
        if action in ('rename', 'edit'):
            segments = [dict(s) for s in record['segments']]
            if action == 'edit':
                segments[0]['text'] = 'Corrected speech.'
            result = site.put(path, json={'title': 'Renamed', 'segments': segments,
                                          'expected_updated_at': record['updated_at']})
        else:
            suffix = '/highlights' if action == 'highlights' else '/generate/en'
            result = site.post(path + suffix, params={'expected_updated_at': record['updated_at']})
        assert result.status_code == 200, result.text
        saved = site.get(path).json()
        saved_warnings = saved['processing_metadata']['warnings']
        live = site.get(f'/api/jobs/{first}').json()['warnings']
        assert ('Prior warning.' in live and cleanup in live and live.count(cleanup) == 1)
        assert all(live.count(note) == 1 for note in notices)
        assert (cleanup in saved_warnings) == persist
        assert not any(note in saved_warnings for note in notices)
        assert set(live) == set(saved_warnings + ([] if persist else [cleanup] + notices))
        assert any('transcript.srt' in w for w in live) == (action != 'edit')
        assert site.get(path + '/download/json').json()['segments'] == saved['segments']
        assert site.get(path + '/download/srt').status_code == (200 if action == 'edit' else 422)
        if kind == 'batch':
            detail = site.get(f'/api/batches/{identifier}').json()
            assert detail['completed'] == 2 and detail['failed'] == 0
            assert set(detail['jobs'][0]['warnings']) == set(live)
            with zipfile.ZipFile(io.BytesIO(site.get(f'/api/batches/{identifier}/download').content)) as archive:
                report = json.loads(archive.read('batch-report.json'))
                assert set(report['items'][0]['warnings']) == set(saved_warnings)
        backup = site.get('/api/library/backup')
        assert backup.status_code == 200
        monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'restored.sqlite3')
        restored = site.post('/api/library/restore', files={'file': ('backup.zip', backup.content)})
        assert restored.status_code == 200, restored.text
        assert site.get(path).json() == saved
