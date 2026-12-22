"""Failed executor acknowledgement must not destroy an owned batch."""
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
import threading

import pytest
from fastapi import HTTPException

import app

URLS = 'https://www.youtube.com/watch?v=dQw4w9WgXcQ\nhttps://www.youtube.com/watch?v=abcdefghijk'
KEY = 'a' * 32


@pytest.fixture
def state(monkeypatch, tmp_path):
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path)
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    monkeypatch.setattr(app, '_submission_key', lambda request: request.headers.get('x-linkscribe-submission-key'))
    journal, marked, calls = {}, [], []

    def create(identifier, items, options, key=None):
        journal[identifier] = (items, options, key)

    def worker(identifier, *args):
        calls.append(identifier)
        batch = app.batches[identifier]
        for child_id in batch.job_ids:
            (app.jobs[child_id].workdir / 'owned.txt').write_text('preserve')
        batch.status = 'done'

    monkeypatch.setattr(app.batch_store, 'create', create)
    monkeypatch.setattr(app.batch_store, 'mark_batch', lambda *args: marked.append(args))
    monkeypatch.setattr(app, '_guarded_batch', worker)
    return journal, marked, calls


def submit(key=None):
    request = SimpleNamespace(headers={'x-linkscribe-submission-key': key} if key else {})
    return app.submit_batch(request, URLS, 'smart', 'auto', 'small', True, False, 'none', False, False)


@pytest.mark.parametrize('key', [None, KEY])
def test_started_callback_keeps_batch_and_journal(state, monkeypatch, key):
    journal, marked, calls = state

    def run_then_raise(fn, *args):
        thread = threading.Thread(target=fn, args=args)
        thread.start()
        thread.join(timeout=5)
        assert not thread.is_alive()
        raise RuntimeError('owned late acknowledgement fault')

    monkeypatch.setattr(app, 'pool', SimpleNamespace(submit=run_then_raise))
    with pytest.raises(HTTPException) as caught:
        submit(key)
    assert caught.value.status_code == 503
    assert len(calls) == 1
    identifier = calls[0]
    assert journal[identifier][2] == key
    assert not marked
    batch = app.batches[identifier]
    assert batch.status == 'done'
    assert batch.workdir.is_dir()
    for child in batch.job_ids:
        assert (app.jobs[child].workdir / 'owned.txt').read_text() == 'preserve'


@pytest.mark.parametrize('key', [None, KEY])
def test_enqueued_callback_cannot_run_after_rollback(state, monkeypatch, key):
    journal, marked, calls = state
    late = []

    def enqueue_then_raise(fn, *args):
        late.append((fn, args))
        raise RuntimeError('owned thread start fault')

    monkeypatch.setattr(app, 'pool', SimpleNamespace(submit=enqueue_then_raise))
    with pytest.raises(HTTPException) as caught:
        submit(key)
    assert caught.value.status_code == 503
    identifier = next(iter(journal))
    assert marked == [(identifier, 'error')]
    assert not app.jobs and not app.batches
    for fn, args in late:
        fn(*args)
    assert not calls


def test_real_executor_thread_start_failure_fences_queued_callback(state, monkeypatch):
    journal, marked, calls = state
    with ThreadPoolExecutor(max_workers=1) as executor:
        monkeypatch.setattr(app, 'pool', executor)

        def fail_to_start():
            raise RuntimeError('owned thread start fault')

        with monkeypatch.context() as fault:
            fault.setattr(executor, '_adjust_thread_count', fail_to_start)
            with pytest.raises(HTTPException) as caught:
                submit()
        assert caught.value.status_code == 503
        failed = next(iter(journal))
        assert not app.jobs and not app.batches
        accepted = submit()['id']
        executor.submit(lambda: None).result(timeout=5)
        assert calls == [accepted]
        assert marked == [(failed, 'error')]
        assert app.batches[accepted].status == 'done'
