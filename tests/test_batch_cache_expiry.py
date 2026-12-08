"""Terminal batch expiry must release abandoned children, not active media."""
from types import SimpleNamespace

import pytest
import app

NOW = 100_000.0


@pytest.fixture
def caches(monkeypatch, tmp_path):
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    clock = SimpleNamespace(time=lambda: NOW)
    monkeypatch.setattr(app, 'time', clock)

    def batch(name, status, age):
        path = tmp_path / 'batches' / name
        path.mkdir(parents=True)
        result = app.Batch(name, path, [], status=status,
                           finished_at=NOW - age)
        app.batches[name] = result
        return result

    def job(name, parent=None, *, status='queued', finished_at=0.0,
            cleanup_pending=False):
        path = tmp_path / name
        path.mkdir()
        (path / 'input.part').write_bytes(b'temporary media')
        result = app.Job(name, path, 'https://vimeo.com/12345678',
                         status=status, finished_at=finished_at,
                         batch_id=parent.id if parent else '',
                         cleanup_pending=cleanup_pending)
        app.jobs[name] = result
        if parent:
            parent.job_ids.append(name)
        return result

    return batch, job, clock


@pytest.mark.parametrize('status', ['error', 'done'])
def test_expired_terminal_batch_releases_unfinished_children(caches, status):
    batch, job, _ = caches
    parent = batch('parent', status, app.JOB_TTL + 1)
    children = [job('queued', parent), job('working', parent, status='working'),
                job('done', parent, status='done', finished_at=NOW - app.JOB_TTL - 10)]
    app._cleanup_expired()
    assert parent.id not in app.batches and not parent.workdir.exists()
    for child in children:
        assert child.id not in app.jobs and not child.workdir.exists()
    # Repeated polling is harmless.
    app._cleanup_expired()


@pytest.mark.parametrize('status', ['queued', 'working'])
def test_active_parent_is_not_expired_even_with_stale_timestamp(caches, status):
    batch, job, _ = caches
    parent = batch('parent', status, app.JOB_TTL + 1)
    child = job('child', parent, status='done', finished_at=NOW - app.JOB_TTL - 10)
    app._cleanup_expired()
    assert app.batches[parent.id] is parent and parent.workdir.exists()
    assert app.jobs[child.id] is child and child.workdir.exists()


def test_cleanup_pending_keeps_parent_until_media_owner_finishes(caches):
    batch, job, _ = caches
    parent = batch('parent', 'error', app.JOB_TTL + 1)
    owner = job('owner', parent, status='done', cleanup_pending=True,
                finished_at=NOW - app.JOB_TTL - 1)
    abandoned = job('abandoned', parent)
    app._cleanup_expired()
    assert app.batches[parent.id] is parent and parent.workdir.exists()
    assert app.jobs[owner.id] is owner and owner.workdir.exists()
    assert app.jobs[abandoned.id] is abandoned and abandoned.workdir.exists()
    owner.cleanup_pending = False
    app._cleanup_expired()
    assert not app.jobs and not app.batches
    assert not any(obj.workdir.exists() for obj in (parent, owner, abandoned))


def test_terminal_parent_boundary_and_standalone_expiry(caches):
    batch, job, clock = caches
    parent = batch('parent', 'error', app.JOB_TTL)
    child = job('unstarted', parent)
    expired = job('expired', status='done', finished_at=NOW - app.JOB_TTL - 1)
    active = job('active', status='working')
    app._cleanup_expired()
    assert parent.id in app.batches and parent.workdir.exists()
    assert child.id in app.jobs and child.workdir.exists()
    assert expired.id not in app.jobs and not expired.workdir.exists()
    assert app.jobs[active.id] is active and active.workdir.exists()
    clock.time = lambda: NOW + 1
    app._cleanup_expired()
    assert not app.batches and not parent.workdir.exists()
    assert set(app.jobs) == {active.id} and not child.workdir.exists()
    assert active.workdir.exists()
