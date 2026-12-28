"""Batch history must not conceal live cleanup diagnostics that failed to persist."""
import io
import json
from concurrent.futures import ThreadPoolExecutor
from time import monotonic, sleep
import zipfile

import pytest
from fastapi.testclient import TestClient

import app
import library

URLS = 'https://vimeo.com/12345671\nhttps://vimeo.com/12345672'
SEGMENTS = [{'start': 0.0, 'end': 1.0, 'text': 'Η συνάντηση εγκρίθηκε.'}]


def history(site, batch):
    return next(row for row in site.get('/api/batches').json()['items'] if row['id'] == batch)


@pytest.mark.parametrize('persist', [True, False])
def test_history_live_cleanup_matches_detail(monkeypatch, tmp_path, persist):
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    processed = []

    def process(identifier, source, *args):
        app._write_exports(identifier, SEGMENTS, 'el', 'local_audio_ai')
        processed.append(identifier)
        if len(processed) == 1:
            # Unlinking a directory fails in the actual filesystem.
            (app.jobs[identifier].workdir / 'audio.blocked').mkdir()
            if not persist:
                with library._transaction() as db:
                    db.execute('''CREATE TRIGGER reject_cleanup BEFORE UPDATE OF processing_metadata
                        ON transcripts WHEN instr(NEW.processing_metadata, 'Some temporary media') > 0
                        BEGIN SELECT RAISE(ABORT, 'controlled write failure'); END''')

    monkeypatch.setattr(app, '_process_link', process)
    with ThreadPoolExecutor(max_workers=1) as executor:
        monkeypatch.setattr(app, 'pool', executor)
        with TestClient(app.app) as site:
            response = site.post('/api/batch', data={'urls': URLS, 'mode': 'audio', 'consent': 'true'})
            assert response.status_code == 200, response.text
            batch = response.json()['id']
            path = f'/api/batches/{batch}'
            deadline = monotonic() + 10
            while monotonic() < deadline:
                detail = site.get(path).json()
                if detail['status'] == 'done' and detail['completed'] == 2:
                    break
                sleep(.02)
            else:
                pytest.fail(f'Batch did not finish: {detail}')
            first, second = processed
            assert detail['failed'] == 0
            assert detail['with_warnings'] == 1
            assert any('temporary media' in w.lower() for w in detail['jobs'][0]['warnings'])
            assert not detail['jobs'][1]['warnings']
            assert history(site, batch)['with_warnings'] == 1
            record_path = f'/api/library/{first}'
            record = site.get(record_path).json()
            assert bool(record['processing_metadata'].get('warnings')) == persist
            # A title-only edit refreshes the live result without changing source.
            response = site.put(record_path, json={'title': 'Ενημερωμένη συνάντηση',
                'segments': record['segments'], 'expected_updated_at': record['updated_at']})
            assert response.status_code == 200, response.text
            assert site.get(path).json()['with_warnings'] == history(site, batch)['with_warnings'] == 1
            assert site.get('/api/library', params={'q': 'συναντηση εγκριθηκε'}).json()['items']
            assert site.get(record_path + '/download/json').json()['segments'] == SEGMENTS
            with zipfile.ZipFile(io.BytesIO(site.get(path + '/download').content)) as archive:
                assert archive.testzip() is None
                report = json.loads(archive.read('batch-report.json'))
                assert report['completed'] == 2 and report['failed'] == 0
                # The durable export cannot claim an unsuccessful write was saved.
                assert ('Some temporary media' in json.dumps(report)) == persist
            with zipfile.ZipFile(io.BytesIO(site.get('/api/library/backup').content)) as archive:
                assert archive.testzip() is None
                assert (b'Some temporary media' in archive.read('transcripts.json')) == persist
            # Simulate the loss of volatile state. The durable history still
            # reports any warning that really was saved.
            with app.lock:
                app.jobs.clear()
                app.batches.clear()
            assert site.get(path).json()['with_warnings'] == history(site, batch)['with_warnings'] == int(persist)
            assert site.get(record_path + '/download/txt').status_code == 200


def test_history_does_not_count_stale_live_warning_after_deletion(monkeypatch, tmp_path):
    import batch_store
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    batch, job = 'a' * 32, 'b' * 32
    source = URLS.splitlines()[0]
    batch_store.create(batch, [{'id': job, 'source': source, 'title': 'Saved'}], {})
    library.save(job, source, 'Saved', 'el', 'local_audio_ai', SEGMENTS)
    batch_store.mark_item(job, 'done', library_id=job)
    batch_store.mark_batch(batch, 'done')
    # A cached success may outlive a durable deletion. It cannot authorize a
    # warning count for a terminal removed record or a different batch.
    app.jobs[job] = app.Job(id=job, workdir=tmp_path / job, source=source,
                            batch_id='c' * 32, status='done', library_id=job,
                            unsaved_cleanup_warnings=['old live-only warning'])
    with TestClient(app.app) as site:
        assert history(site, batch)['with_warnings'] == 0
        app.jobs[job].batch_id = batch
        app.jobs[job].library_id = 'd' * 32
        assert history(site, batch)['with_warnings'] == 0
        app.jobs[job].library_id = job
        assert history(site, batch)['with_warnings'] == 1
        assert batch_store.delete_library_record(job)
        assert history(site, batch)['with_warnings'] == 0
