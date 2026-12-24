"""Recovered job exports must not overwrite linked files or publish a partial ZIP."""
from types import SimpleNamespace
from unittest.mock import Mock
import os
import zipfile

import pytest
import app


@pytest.fixture
def job(tmp_path, monkeypatch):
    workdir = tmp_path / 'job'
    workdir.mkdir()
    job = SimpleNamespace(id='a' * 32, workdir=workdir, source='upload', title='Recording')
    monkeypatch.setattr(app, 'jobs', {job.id: job})
    monkeypatch.setattr(app, '_exports', lambda record, include_zip=False: {
        'transcript.txt': b'new transcript'})
    monkeypatch.setattr(app.library, 'save', Mock())
    monkeypatch.setattr(app, '_complete_job', Mock())
    return job


def _write(job):
    app._write_exports(job.id, [], 'en', 'local_audio_ai')


def _link(path, target, kind):
    try:
        if kind == 'symbolic':
            path.symlink_to(target, target_is_directory=target.is_dir())
        else:
            os.link(target, path)
    except (OSError, NotImplementedError) as exc:
        pytest.skip(f'{kind} link unavailable: {exc}')


@pytest.mark.parametrize('kind', ['symbolic', 'hard'])
@pytest.mark.parametrize('name', ['transcript.txt', 'transcript.zip'])
def test_destination_link_does_not_modify_external_recording(job, tmp_path, name, kind):
    external = tmp_path / 'recording.wav'
    external.write_bytes(b'original recording')
    _link(job.workdir / name, external, kind)
    _write(job)
    assert external.read_bytes() == b'original recording'
    assert not (job.workdir / name).is_symlink()
    assert (job.workdir / 'transcript.txt').read_bytes() == b'new transcript'
    with zipfile.ZipFile(job.workdir / 'transcript.zip') as archive:
        assert archive.read('transcript.txt') == b'new transcript'
    app.library.save.assert_called_once()
    app._complete_job.assert_called_once()
    assert not list(job.workdir.glob('.export-*'))


def test_replaced_workdir_is_not_used(job, tmp_path):
    external = tmp_path / 'external'
    external.mkdir()
    recording = external / 'transcript.txt'
    recording.write_bytes(b'original recording')
    job.workdir.rmdir()
    _link(job.workdir, external, 'symbolic')
    with pytest.raises(OSError):
        _write(job)
    assert recording.read_bytes() == b'original recording'
    assert not (external / 'transcript.zip').exists()
    app.library.save.assert_not_called()


def test_zip_failure_retains_previous_archive_and_removes_partial(job, monkeypatch):
    archive_path = job.workdir / 'transcript.zip'
    archive_path.write_bytes(b'previous archive')
    def fail(contents, stream):
        stream.write(b'partial zip')
        raise OSError('disk write failed')
    monkeypatch.setattr(app, '_write_transcript_zip', fail)
    with pytest.raises(OSError, match='disk write failed'):
        _write(job)
    assert archive_path.read_bytes() == b'previous archive'
    assert not list(job.workdir.glob('.export-*'))
    app.library.save.assert_not_called()
    app._complete_job.assert_not_called()


def test_normal_replacement_preserves_output_and_publishes(job):
    (job.workdir / 'transcript.txt').write_bytes(b'old transcript')
    _write(job)
    assert (job.workdir / 'transcript.txt').read_bytes() == b'new transcript'
    with zipfile.ZipFile(job.workdir / 'transcript.zip') as archive:
        assert archive.read('transcript.txt') == b'new transcript'
    app.library.save.assert_called_once()
    app._complete_job.assert_called_once()
    assert not list(job.workdir.glob('.export-*'))
