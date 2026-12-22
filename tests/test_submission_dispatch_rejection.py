"""A durable receipt must not trap an explicitly rejected standalone dispatch."""
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
import sqlite3
import threading

from fastapi.testclient import TestClient
import pytest

import app
import library

KEY = 'a' * 32
OTHER = 'b' * 32
URL = 'https://vimeo.com/123456789'


@pytest.fixture
def site(tmp_path, monkeypatch):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    media = tmp_path / 'media'
    media.mkdir()
    monkeypatch.setattr(app, 'DATA_DIR', media)
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    calls = []
    def complete(job_id, *args):
        calls.append(job_id)
        app._set(job_id, status='done')
    monkeypatch.setattr(app, '_process_link', complete)
    monkeypatch.setattr(app, '_process_upload', complete)
    with TestClient(app.app) as client:
        yield client, media, calls


def post(client, kind, key=KEY):
    headers = {'X-LinkScribe-Submission-Key': key} if key else {}
    if kind == 'upload':
        return client.post('/api/upload', files={'file': ('owned.wav', b'owned audio')},
                           data={'consent': 'true'}, headers=headers)
    return client.post('/api/link', data={'consent': 'true', 'url': URL}, headers=headers)


@pytest.mark.parametrize('kind', ['link', 'upload'])
@pytest.mark.parametrize('failure', ['shutdown', 'queued_then_raised'])
def test_rejected_dispatch_allows_explicit_retry(site, monkeypatch, kind, failure):
    client, media, calls = site
    existing = app._new_job('uploaded:existing.wav')
    sentinel = existing.workdir / 'keep.txt'
    sentinel.write_text('preserve')
    assert library.reserve_submission(OTHER, 'upload', existing.id)
    late = []
    def enqueue_then_raise(fn, *args):
        late.append((fn, args))
        raise RuntimeError('owned thread start fault')
    executor = ThreadPoolExecutor(max_workers=1)
    executor.shutdown()
    monkeypatch.setattr(app, 'pool', executor if failure == 'shutdown' else
                        SimpleNamespace(submit=enqueue_then_raise))
    failed = post(client, kind)
    assert failed.status_code == 503, failed.text
    assert client.get('/api/submissions/' + KEY).status_code == 404
    assert set(app.jobs) == {existing.id}
    assert list(media.iterdir()) == [existing.workdir]
    # Simulate the queued callback running late after submit raised.
    for fn, args in late:
        fn(*args)
    assert not calls
    monkeypatch.setattr(app, 'pool', SimpleNamespace(submit=lambda fn, *args: fn(*args)))
    retried = post(client, kind)
    assert retried.status_code == 200, retried.text
    identifier = retried.json()['id']
    assert calls == [identifier]
    assert client.get('/api/submissions/' + KEY).json() == {'kind': kind, 'id': identifier}
    assert post(client, kind).status_code == 409
    assert sentinel.read_text() == 'preserve'
    assert library.get_submission(OTHER) == {'kind': 'upload', 'id': existing.id}


@pytest.mark.parametrize('kind', ['link', 'upload'])
@pytest.mark.parametrize('error_type', [RuntimeError, OSError, MemoryError])
def test_started_callback_keeps_receipt_on_submit_exception(site, monkeypatch, kind, error_type):
    client, media, calls = site
    def run_then_raise(fn, *args):
        # A submission error does not prove that no callback began.
        t = threading.Thread(target=fn, args=args)
        t.start()
        t.join(timeout=5)
        assert not t.is_alive()
        raise error_type('owned late dispatch fault')
    monkeypatch.setattr(app, 'pool', SimpleNamespace(submit=run_then_raise))
    response = post(client, kind)
    assert response.status_code == 503
    assert len(calls) == 1
    assert client.get('/api/submissions/' + KEY).json() == {'kind': kind, 'id': calls[0]}
    assert client.get('/api/jobs/' + calls[0]).json()['status'] == 'done'
    assert post(client, kind).status_code == 409
    assert len(calls) == 1


@pytest.mark.parametrize('kind', ['link', 'upload'])
def test_release_storage_fault_remains_uncertain(site, monkeypatch, kind):
    client, media, calls = site
    executor = ThreadPoolExecutor(max_workers=1)
    executor.shutdown()
    monkeypatch.setattr(app, 'pool', executor)
    # Install a real SQLite trigger to deny deletion; do not mock the database.
    assert library.reserve_submission(OTHER, 'link', 'c' * 32)
    with sqlite3.connect(library.DB_FILE) as conn:
        conn.execute("CREATE TRIGGER owned_delete_fault BEFORE DELETE ON submission_receipts "
                     "BEGIN SELECT RAISE(ABORT, 'owned fault'); END")
    response = post(client, kind)
    assert response.status_code == 503
    assert client.get('/api/submissions/' + KEY).status_code == 200
    assert post(client, kind).status_code == 409
    assert not calls and not app.jobs and not list(media.iterdir())


@pytest.mark.parametrize('kind', ['link', 'upload'])
@pytest.mark.parametrize('error_type', [RuntimeError, OSError, MemoryError])
def test_real_executor_thread_start_failure_does_not_run_stale_callback(site, monkeypatch, kind, error_type):
    client, media, calls = site
    with ThreadPoolExecutor(max_workers=1) as executor:
        monkeypatch.setattr(app, 'pool', executor)
        adjust = executor._adjust_thread_count
        def fail_to_start():
            raise error_type('owned thread start fault')
        # CPython has already enqueued the work item when this raises.
        with monkeypatch.context() as fault:
            fault.setattr(executor, '_adjust_thread_count', fail_to_start)
            failed = post(client, kind)
        assert failed.status_code == 503
        assert client.get('/api/submissions/' + KEY).status_code == 404
        assert not app.jobs and not list(media.iterdir())
        assert executor._adjust_thread_count == adjust
        retried = post(client, kind)
        assert retried.status_code == 200, retried.text
        identifier = retried.json()['id']
        # A barrier item on the single worker establishes both queued items
        # have finished, without sleeping or making a timing assumption.
        executor.submit(lambda: None).result(timeout=5)
        assert calls == [identifier]
        assert client.get('/api/jobs/' + identifier).json()['status'] == 'done'
        assert client.get('/api/submissions/' + KEY).json() == {'kind': kind, 'id': identifier}


def test_receipt_release_requires_exact_identity(site):
    assert library.reserve_submission(KEY, 'link', 'c' * 32)
    assert not library.release_submission(KEY, 'upload', 'c' * 32)
    assert not library.release_submission(KEY, 'link', 'd' * 32)
    assert not library.release_submission(OTHER, 'link', 'c' * 32)
    assert library.get_submission(KEY) == {'kind': 'link', 'id': 'c' * 32}
    assert library.release_submission(KEY, 'link', 'c' * 32)
    assert library.get_submission(KEY) is None
