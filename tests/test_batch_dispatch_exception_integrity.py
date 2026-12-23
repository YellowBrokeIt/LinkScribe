"""Batch executor acknowledgement failures preserve durable ownership."""
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
import threading

from fastapi.testclient import TestClient
import pytest

import app
import batch_store
import library

KEY = 'a' * 32
RETRY = 'b' * 32
URLS = 'https://vimeo.com/123456789\nhttps://vimeo.com/123456790'


@pytest.fixture
def site(tmp_path, monkeypatch):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'media')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    unrelated = app._new_job('uploaded:existing.wav')
    sentinel = unrelated.workdir / 'owned.txt'
    sentinel.write_text('preserve')
    calls = []

    def worker(identifier, *args):
        calls.append(identifier)
        batch_store.mark_batch(identifier, 'working')
        batch = app.batches[identifier]
        batch.status = 'working'
        for child in batch.job_ids:
            (app.jobs[child].workdir / 'owned.txt').write_text('worker owns this')

    monkeypatch.setattr(app, '_guarded_batch', worker)
    yield TestClient(app.app), unrelated, sentinel, calls


def post(client, key):
    return client.post('/api/batch', data={'urls': URLS, 'consent': 'true', 'mode': 'audio'},
                       headers={'X-LinkScribe-Submission-Key': key})


@pytest.mark.parametrize('error_type', [RuntimeError, OSError, MemoryError, TypeError])
def test_queued_batch_failure_is_fenced_with_durable_receipt(site, monkeypatch, error_type):
    client, unrelated, sentinel, calls = site
    with ThreadPoolExecutor(max_workers=1) as executor:
        monkeypatch.setattr(app, 'pool', executor)

        def fail_to_start():
            raise error_type('owned thread start fault')

        # CPython has already enqueued the callback at this boundary.
        with monkeypatch.context() as fault:
            fault.setattr(executor, '_adjust_thread_count', fail_to_start)
            rejected = post(client, KEY)
        assert rejected.status_code == 503, rejected.text
        receipt = client.get('/api/submissions/' + KEY).json()
        failed = receipt['id']
        assert receipt == {'kind': 'batch', 'id': failed}
        record = batch_store.get(failed)
        assert record['status'] == 'error'
        assert set(app.jobs) == {unrelated.id} and not app.batches
        assert not (app.DATA_DIR / 'batches' / failed).exists()
        assert all(not (app.DATA_DIR / child['id']).exists() for child in record['jobs'])
        assert post(client, KEY).status_code == 409
        retry = post(client, RETRY)
        assert retry.status_code == 200, retry.text
        accepted = retry.json()['id']
        # Both queued callbacks are now processed on the same real worker.
        executor.submit(lambda: None).result(timeout=5)
        assert calls == [accepted]
        assert batch_store.get(failed)['status'] == 'error'
        assert batch_store.get(accepted)['status'] == 'working'
        assert client.get('/api/submissions/' + RETRY).json() == {'kind': 'batch', 'id': accepted}
        assert sentinel.read_text() == 'preserve'


@pytest.mark.parametrize('error_type', [RuntimeError, OSError, MemoryError, TypeError])
def test_started_batch_keeps_owned_files_and_receipt(site, monkeypatch, error_type):
    client, unrelated, sentinel, calls = site

    def run_then_raise(fn, *args):
        thread = threading.Thread(target=fn, args=args)
        thread.start()
        thread.join(timeout=5)
        assert not thread.is_alive()
        raise error_type('owned late acknowledgement fault')

    monkeypatch.setattr(app, 'pool', SimpleNamespace(submit=run_then_raise))
    rejected = post(client, KEY)
    assert rejected.status_code == 503, rejected.text
    assert len(calls) == 1
    identifier = calls[0]
    assert client.get('/api/submissions/' + KEY).json() == {'kind': 'batch', 'id': identifier}
    record = batch_store.get(identifier)
    assert record['status'] == 'working'
    batch = app.batches[identifier]
    assert batch.workdir.is_dir()
    assert batch.job_ids == [child['id'] for child in record['jobs']]
    for child in batch.job_ids:
        assert (app.jobs[child].workdir / 'owned.txt').read_text() == 'worker owns this'
    assert post(client, KEY).status_code == 409
    assert calls == [identifier]
    assert sentinel.read_text() == 'preserve'
