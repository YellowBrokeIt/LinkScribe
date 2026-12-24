"""Startup rollback must preserve existing and unexpectedly populated directories."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
import app
import library


@pytest.fixture
def recovery(tmp_path, monkeypatch):
    batch_id, first, second = 'b' * 32, '1' * 32, '2' * 32
    entries = [dict(id=identifier, title='Recording', source=url) for identifier, url in (
        (first, 'https://www.youtube.com/watch?v=aaaaaaaaaaa'),
        (second, 'https://www.youtube.com/watch?v=bbbbbbbbbbb'))]
    options = dict(
        mode='audio', language='en', model='tiny', speakers=False, target='none',
        summary=False, highlights=False)
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    app.batch_store.create(batch_id, entries, options)
    mark = Mock(wraps=app.batch_store.mark_batch)
    submit = Mock(side_effect=RuntimeError('executor unavailable'))
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path)
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    monkeypatch.setattr(app.batch_store, 'mark_batch', mark)
    monkeypatch.setattr(app, 'pool', SimpleNamespace(submit=submit))
    return SimpleNamespace(batch=tmp_path / 'batches' / batch_id,
                           first=tmp_path / first, second=tmp_path / second,
                           mark=mark, submit=submit, batch_id=batch_id)


def _write(directory, name='transcript.txt'):
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_bytes(b'preserve this')
    return path


def _failed(recovery):
    assert not app.jobs and not app.batches
    recovery.mark.assert_called_once_with(recovery.batch_id, 'error')
    assert app.batch_store.get(recovery.batch_id)['status'] == 'error'


def test_failed_submission_preserves_existing_exports(recovery):
    exports = [_write(recovery.first), _write(recovery.batch, 'batch.zip')]
    app._restore_pending_batches()
    _failed(recovery)
    recovery.submit.assert_called_once()
    assert all(path.read_bytes() == b'preserve this' for path in exports)
    assert not recovery.second.exists()


def test_cleanup_failure_preserves_unexpected_directory_and_other_export(recovery):
    export = _write(recovery.first)
    stale = _write(recovery.first, 'audio.webm.part')
    recording = _write(recovery.second / 'input.dir', 'recording.wav')
    app._restore_pending_batches()
    _failed(recovery)
    recovery.submit.assert_not_called()
    assert not stale.exists()
    assert export.read_bytes() == recording.read_bytes() == b'preserve this'
    assert not recovery.batch.exists()


def test_failed_submission_removes_only_new_empty_directories(recovery):
    app._restore_pending_batches()
    _failed(recovery)
    recovery.submit.assert_called_once()
    assert not any(path.exists() for path in (recovery.first, recovery.second, recovery.batch))


def test_new_directory_populated_before_failed_submission_is_retained(recovery):
    def fail(*args):
        _write(recovery.first)
        raise RuntimeError('executor unavailable')
    recovery.submit.side_effect = fail
    app._restore_pending_batches()
    _failed(recovery)
    assert (recovery.first / 'transcript.txt').read_bytes() == b'preserve this'
    assert not recovery.second.exists() and not recovery.batch.exists()


def test_successful_submission_retains_reservations(recovery):
    recovery.submit.side_effect = None
    export = _write(recovery.first)
    media = _write(recovery.first, 'input.wav')
    app._restore_pending_batches()
    recovery.submit.assert_called_once()
    recovery.mark.assert_not_called()
    assert app.batch_store.get(recovery.batch_id)['status'] == 'queued'
    assert len(app.jobs) == 2 and len(app.batches) == 1
    assert all(path.is_dir() for path in (recovery.first, recovery.second, recovery.batch))
    assert export.read_bytes() == b'preserve this' and not media.exists()
