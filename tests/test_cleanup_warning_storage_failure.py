"""A failure to persist a post-save cleanup notice must not abort a batch."""
from pathlib import Path
import io
import json
import zipfile

import pytest
from fastapi.testclient import TestClient

import app
import batch_store
import library

FIRST = 'https://vimeo.com/12345671'
SECOND = 'https://vimeo.com/12345672'
SEGMENTS = [{'start': 0.0, 'end': 1.0, 'text': 'Original speech.'}]


@pytest.mark.parametrize('kind', ['upload', 'batch'])
@pytest.mark.parametrize('fault', ['mkdir', 'sqlite'])
def test_failed_warning_write_preserves_completed_work(monkeypatch, tmp_path, kind, fault):
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library' / 'library.sqlite3')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    monkeypatch.setattr(app.pool, 'submit', lambda fn, *args: fn(*args))
    original_mkdir, original_unlink = Path.mkdir, Path.unlink
    armed = False
    attempted = []
    processed = []

    def mkdir(path, *args, **kwargs):
        nonlocal armed
        if fault == 'mkdir' and armed and path == library.DB_FILE.parent:
            armed = False
            attempted.append('mkdir')
            raise PermissionError('private database directory details')
        return original_mkdir(path, *args, **kwargs)

    def unlink(path, *args, **kwargs):
        if path.name == 'audio.blocked':
            raise PermissionError('private media details')
        return original_unlink(path, *args, **kwargs)

    monkeypatch.setattr(Path, 'mkdir', mkdir)
    monkeypatch.setattr(Path, 'unlink', unlink)

    def process(job_id, source, *args):
        nonlocal armed
        processed.append(job_id)
        first = len(processed) == 1
        app._write_exports(job_id, SEGMENTS, 'en', 'local_audio_ai',
                           processing_metadata={'warnings': ['Prior warning.']})
        if not first:
            return
        job = app.jobs[job_id]
        (job.workdir / 'audio.blocked').write_bytes(b'cannot remove')
        (job.workdir / 'audio.extra').write_bytes(b'can remove')
        if fault == 'sqlite':
            with library._transaction() as db:
                db.execute("""CREATE TRIGGER reject_cleanup_warning BEFORE UPDATE OF processing_metadata
                            ON transcripts BEGIN SELECT RAISE(ABORT, 'private database details'); END""")
            attempted.append('sqlite')
        else:
            # The next database access is the actual library warning append.
            # Let all later accesses succeed, modelling a transient directory error.
            armed = True

    monkeypatch.setattr(app, '_process_upload' if kind == 'upload' else '_process_link', process)
    with TestClient(app.app) as site:
        if kind == 'upload':
            response = site.post('/api/upload', files={'file': ('owned.wav', b'owned media')},
                                 data={'consent': 'true'})
        else:
            response = site.post('/api/batch', data={'urls': FIRST + '\n' + SECOND,
                                 'mode': 'audio', 'consent': 'true'})
        assert attempted == [fault]
        assert response.status_code == 200, response.text
        identifier = response.json()['id']
        assert len(processed) == (1 if kind == 'upload' else 2)
        first = processed[0]
        status = site.get(f'/api/jobs/{first}').json()
        assert status['status'] == 'done'
        assert not app.jobs[first].cleanup_pending
        assert 'Prior warning.' in status['warnings']
        assert any('temporary media could not be removed' in w.lower() for w in status['warnings'])
        assert any('could not be saved' in w.lower() for w in status['warnings'])
        assert 'private' not in ' '.join(status['warnings']).lower()
        assert (app.DATA_DIR / first / 'audio.blocked').exists()
        assert not (app.DATA_DIR / first / 'audio.extra').exists()
        record = library.get(first)
        assert record['segments'] == SEGMENTS
        # A failed durable write must not be reported as a successful one.
        assert record['processing_metadata']['warnings'] == ['Prior warning.']
        assert site.get(f'/api/library/{first}/download/json').json()['segments'] == SEGMENTS
        if kind == 'batch':
            saved = batch_store.get(identifier)
            assert saved['status'] == 'done'
            assert [item['status'] for item in saved['jobs']] == ['done', 'done']
            assert library.get(processed[1])['segments'] == SEGMENTS
            view = site.get(f'/api/batches/{identifier}').json()
            assert view['completed'] == 2 and view['failed'] == 0
            assert any('could not be saved' in w.lower() for w in view['jobs'][0]['warnings'])
            with zipfile.ZipFile(io.BytesIO(site.get(f'/api/batches/{identifier}/download').content)) as archive:
                report = json.loads(archive.read('batch-report.json'))
                assert report['completed'] == 2 and report['failed'] == 0
                assert sum(n.endswith('/transcript.txt') for n in archive.namelist()) == 2
        assert app._active_count() == 0
