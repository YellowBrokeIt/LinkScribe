"""Cleanup must never follow a redirected job directory into user files."""
from types import SimpleNamespace

import pytest
import app


def _symlink(link, target, *, directory=False):
    try:
        link.symlink_to(target, target_is_directory=directory)
    except (OSError, NotImplementedError) as exc:
        pytest.skip(f"Symbolic links unavailable: {type(exc).__name__}")


def test_redirected_workdir_preserves_external_media(tmp_path):
    external = tmp_path / 'recordings'
    external.mkdir()
    media = external / 'input.wav'
    media.write_bytes(b'original recording')
    audio = external / 'audio.mp3'
    audio.write_bytes(b'original audio')
    redirected = tmp_path / 'job'
    _symlink(redirected, external, directory=True)
    with pytest.raises(OSError):
        app._cleanup_job_inputs(SimpleNamespace(workdir=redirected))
    assert redirected.is_symlink()
    assert media.read_bytes() == b'original recording'
    assert audio.read_bytes() == b'original audio'


def test_dangling_redirect_is_reported(tmp_path):
    redirected = tmp_path / 'job'
    _symlink(redirected, tmp_path / 'missing', directory=True)
    with pytest.raises(OSError):
        app._cleanup_job_inputs(SimpleNamespace(workdir=redirected))
    assert redirected.is_symlink()


def test_child_link_is_unlinked_without_following_it(tmp_path):
    external = tmp_path / 'recording.wav'
    external.write_bytes(b'original recording')
    workdir = tmp_path / 'job'
    workdir.mkdir()
    link = workdir / 'input.wav'
    _symlink(link, external)
    app._cleanup_job_inputs(SimpleNamespace(workdir=workdir))
    assert not link.is_symlink()
    assert external.read_bytes() == b'original recording'


def test_regular_cleanup_preserves_exports(tmp_path):
    media = tmp_path / 'input.wav'
    part = tmp_path / 'audio.mp3.part'
    export = tmp_path / 'transcript.txt'
    for path in (media, part, export):
        path.write_bytes(b'contents')
    app._cleanup_job_inputs(SimpleNamespace(workdir=tmp_path))
    assert not media.exists() and not part.exists()
    assert export.read_bytes() == b'contents'


def test_missing_workdir_is_harmless(tmp_path):
    app._cleanup_job_inputs(SimpleNamespace(workdir=tmp_path / 'missing'))


def test_unexpected_child_directory_does_not_stop_other_cleanup(tmp_path):
    unexpected = tmp_path / 'input.dir'
    unexpected.mkdir()
    retained = unexpected / 'original.wav'
    retained.write_bytes(b'original recording')
    part = tmp_path / 'audio.mp3.part'
    part.write_bytes(b'temporary media')
    with pytest.raises(OSError):
        app._cleanup_job_inputs(SimpleNamespace(workdir=tmp_path))
    assert retained.read_bytes() == b'original recording'
    assert not part.exists()
