"""Startup recovery must not leave phantom jobs or occupy queue capacity."""
from pathlib import Path
import sqlite3

import pytest

import app
import batch_store
import library


BAD, GOOD, ACTIVE = 'a' * 32, 'b' * 32, 'c' * 32
FIRST, SECOND, NEXT = '1' * 32, '2' * 32, '3' * 32
OPTIONS = dict(mode='audio', language='el', model='small', speakers=False,
               target='none', summary=False, highlights=False)


@pytest.fixture
def recovery(monkeypatch, tmp_path):
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    for batch_id, ids in ((BAD, [FIRST, SECOND]), (GOOD, [NEXT])):
        batch_store.create(batch_id, [dict(id=identifier,
            source=f'https://vimeo.com/{index + 12345671}', title='Ελληνικά')
            for index, identifier in enumerate(ids)], OPTIONS)
    active_dir = app.DATA_DIR / ACTIVE
    active_dir.mkdir(parents=True)
    (active_dir / 'input.wav').write_bytes(b'unrelated upload')
    active = app.Job(id=ACTIVE, workdir=active_dir, source='upload')
    app.jobs[ACTIVE] = active
    first_dir = app.DATA_DIR / FIRST
    first_dir.mkdir()
    (first_dir / 'audio.webm.part').write_bytes(b'interrupted download')
    (first_dir / 'retained-export.txt').write_bytes(b'previous user export')
    submitted = []
    monkeypatch.setattr(app.pool, 'submit', lambda fn, batch_id, *args: submitted.append(batch_id))
    return active, submitted


@pytest.mark.parametrize('fault', ['mkdir', 'cleanup', 'executor', 'journal'])
def test_failed_recovery_releases_only_its_reservations(recovery, monkeypatch, fault):
    active, submitted = recovery
    if fault == 'mkdir':
        original = Path.mkdir
        def mkdir(path, *args, **kwargs):
            if path == app.DATA_DIR / SECOND:
                raise OSError('injected directory failure')
            return original(path, *args, **kwargs)
        monkeypatch.setattr(Path, 'mkdir', mkdir)
    elif fault == 'cleanup':
        original = app._cleanup_job_inputs
        def cleanup(job):
            if job.id == SECOND:
                raise OSError('injected cleanup failure')
            return original(job)
        monkeypatch.setattr(app, '_cleanup_job_inputs', cleanup)
    else:
        def submit(fn, batch_id, *args):
            if batch_id == BAD:
                raise RuntimeError('injected executor failure')
            submitted.append(batch_id)
        monkeypatch.setattr(app.pool, 'submit', submit)
        if fault == 'journal':
            original = batch_store.mark_batch
            def mark_batch(batch_id, status):
                if batch_id == BAD:
                    raise sqlite3.OperationalError('injected journal write failure')
                return original(batch_id, status)
            monkeypatch.setattr(batch_store, 'mark_batch', mark_batch)

    app._restore_pending_batches()
    assert set(app.batches) == {GOOD}
    assert set(app.jobs) == {ACTIVE, NEXT}
    assert app._active_count() == 2
    assert app.jobs[ACTIVE] is active
    assert (active.workdir / 'input.wav').read_bytes() == b'unrelated upload'
    # Recovery owns its reservations and temporary media, not the pre-existing directory.
    assert (app.DATA_DIR / FIRST / 'retained-export.txt').read_bytes() == b'previous user export'
    assert not list((app.DATA_DIR / FIRST).glob('audio.*'))
    assert not (app.DATA_DIR / SECOND).exists()
    assert not (app.DATA_DIR / 'batches' / BAD).exists()
    assert submitted == [GOOD]
    assert batch_store.get(BAD)['status'] == ('queued' if fault == 'journal' else 'error')
    assert [item['id'] for item in batch_store.get(BAD)['jobs']] == [FIRST, SECOND]
    assert batch_store.get(GOOD)['status'] == 'queued'


def test_existing_job_identity_is_not_overwritten(recovery):
    active, submitted = recovery
    existing_dir = app.DATA_DIR / SECOND
    existing_dir.mkdir()
    (existing_dir / 'input.wav').write_bytes(b'other job')
    existing = app.Job(id=SECOND, workdir=existing_dir, source='upload')
    app.jobs[SECOND] = existing
    app._restore_pending_batches()
    assert app.jobs[SECOND] is existing
    assert (existing_dir / 'input.wav').read_bytes() == b'other job'
    assert set(app.batches) == {GOOD}
    assert submitted == [GOOD]
    assert batch_store.get(BAD)['status'] == 'error'


def test_successful_recovery_retains_owned_jobs(recovery):
    active, submitted = recovery
    app._restore_pending_batches()
    assert set(app.batches) == {BAD, GOOD}
    assert set(app.jobs) == {ACTIVE, FIRST, SECOND, NEXT}
    assert submitted == [BAD, GOOD]
    assert not (app.DATA_DIR / FIRST / 'audio.webm.part').exists()
    assert (app.DATA_DIR / FIRST / 'retained-export.txt').read_bytes() == b'previous user export'
    assert (active.workdir / 'input.wav').read_bytes() == b'unrelated upload'
