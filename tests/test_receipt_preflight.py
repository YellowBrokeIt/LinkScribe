"""Exercise durable receipt admission through the actual API and SQLite."""
from concurrent.futures import ThreadPoolExecutor
import sqlite3
import threading
from types import SimpleNamespace

from fastapi.testclient import TestClient
import pytest

import app
import batch_store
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
    scheduled = []
    monkeypatch.setattr(app, 'pool', SimpleNamespace(submit=lambda *args: scheduled.append(args)))
    with TestClient(app.app) as client:
        yield client, media, scheduled


def post(client, kind, key=KEY):
    headers = {'X-LinkScribe-Submission-Key': key} if key else {}
    data = {'consent': 'true'}
    if kind == 'upload':
        return client.post('/api/upload', data=data, files={'file': ('owned.wav', b'owned audio')}, headers=headers)
    data['urls' if kind == 'batch' else 'url'] = URL
    return client.post('/api/' + kind, data=data, headers=headers)


@pytest.mark.parametrize('first_kind', ['link', 'upload', 'batch'])
@pytest.mark.parametrize('retry_kind', ['link', 'upload', 'batch'])
def test_committed_receipt_precedes_full_queue(site, monkeypatch, first_kind, retry_kind):
    client, media, scheduled = site
    first = post(client, first_kind)
    assert first.status_code == 200, first.text
    identifier = first.json()['id']
    monkeypatch.setattr(app, 'MAX_ACTIVE', app._active_count())
    before = sorted(str(p.relative_to(media)) for p in media.rglob('*'))
    replay = post(client, retry_kind)
    assert replay.status_code == 409, replay.text
    assert client.get('/api/submissions/' + KEY).json() == {'kind': first_kind, 'id': identifier}
    assert post(client, retry_kind, OTHER).status_code == 429
    assert len(scheduled) == 1
    assert sorted(str(p.relative_to(media)) for p in media.rglob('*')) == before


@pytest.mark.parametrize('kind', ['link', 'upload', 'batch'])
def test_committed_receipt_does_not_reserve_work(site, monkeypatch, kind):
    client, media, scheduled = site
    assert post(client, 'link').status_code == 200
    def no_reservation(*args, **kwargs):
        raise AssertionError('A known duplicate reserved another job')
    monkeypatch.setattr(app, '_new_job', no_reservation)
    assert post(client, kind).status_code == 409
    assert len(scheduled) == 1


def test_concurrent_requests_still_use_atomic_write(site, monkeypatch):
    client, media, scheduled = site
    # Force all four preliminary reads to miss before any INSERT, rather
    # than letting an already committed receipt short-circuit the race.
    original = library.get_submission
    barrier = threading.Barrier(4)
    def simultaneous_miss(key):
        found = original(key)
        assert found is None
        barrier.wait(timeout=10)
        return found
    monkeypatch.setattr(library, 'get_submission', simultaneous_miss)
    with ThreadPoolExecutor(max_workers=4) as pool:
        statuses = list(pool.map(lambda _: post(client, 'link').status_code, range(4)))
    assert sorted(statuses) == [200, 409, 409, 409]
    assert len(scheduled) == 1
    assert len(app.jobs) == 1


def test_actual_batch_rollback_and_retry(site):
    client, media, scheduled = site
    with batch_store._db() as conn:
        conn.execute("""CREATE TRIGGER owned_fault BEFORE INSERT ON batch_queue_items
                      WHEN NEW.position=1 BEGIN SELECT RAISE(ABORT, 'owned fault'); END""")
    data = {'consent': 'true', 'urls': URL + '\nhttps://vimeo.com/987654321'}
    headers = {'X-LinkScribe-Submission-Key': KEY}
    failed = client.post('/api/batch', data=data, headers=headers)
    assert failed.status_code == 503, failed.text
    assert client.get('/api/submissions/' + KEY).status_code == 404
    assert not app.jobs and not app.batches and not scheduled
    with sqlite3.connect(library.DB_FILE) as conn:
        assert conn.execute('SELECT count(*) FROM batch_queue').fetchone() == (0,)
        assert conn.execute('SELECT count(*) FROM batch_queue_items').fetchone() == (0,)
        conn.execute('DROP TRIGGER owned_fault')
    retried = client.post('/api/batch', data=data, headers=headers)
    assert retried.status_code == 200, retried.text
    assert client.get('/api/submissions/' + KEY).json() == {'kind': 'batch', 'id': retried.json()['id']}
    assert len(scheduled) == 1


@pytest.mark.parametrize('kind', ['link', 'upload', 'batch'])
def test_failed_lookup_is_not_definite_rejection(site, monkeypatch, kind):
    client, media, scheduled = site
    def fault(*args):
        raise sqlite3.OperationalError('owned storage fault')
    monkeypatch.setattr(library, 'get_submission', fault)
    assert post(client, kind).status_code == 503
    assert not app.jobs and not app.batches and not scheduled
    assert not list(media.iterdir())
