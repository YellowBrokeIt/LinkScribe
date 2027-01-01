"""A cache copy must not write to or delete a replaced destination root."""
import importlib.util
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location('prepare_speech_destination', Path(__file__).resolve().parents[1] / 'distribution/prepare_speech.py')
prepare = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(prepare)


@pytest.fixture
def selected(tmp_path):
    repo = tmp_path / 'original' / prepare.MODEL_REPOS['tiny']
    snapshot = repo / 'snapshots' / ('a' * 40)
    snapshot.mkdir(parents=True)
    (repo / 'refs').mkdir()
    (repo / 'refs/main').write_text(snapshot.name, encoding='ascii')
    for name in (*prepare.REQUIRED, 'vocabulary.json'):
        (snapshot / name).write_bytes(name.encode())
    return snapshot


def replace_root(destination, moved, *, symlink=False):
    destination.rename(moved)
    if symlink:
        foreign = destination.parent / 'foreign'
        foreign.mkdir()
        try:
            destination.symlink_to(foreign, target_is_directory=True)
        except OSError:
            pytest.skip('Directory symlink creation unavailable')
    else:
        foreign = destination
        foreign.mkdir()
    (foreign / 'keep.txt').write_bytes(b'unrelated existing data')
    return foreign


@pytest.mark.parametrize('phase', ['source_hash', 'copy', 'verification'])
@pytest.mark.parametrize('symlink', [False, True])
def test_destination_replacement_is_not_written_or_removed(tmp_path, selected, monkeypatch, phase, symlink):
    destination, moved = tmp_path / 'portable', tmp_path / 'moved'
    old_digest, old_copy = prepare.digest, prepare.shutil.copyfile
    foreign = None

    def swap():
        nonlocal foreign
        if foreign is None:
            foreign = replace_root(destination, moved, symlink=symlink)

    def digest(path):
        result = old_digest(path)
        if path.name == 'model.bin' and (
            (phase == 'source_hash' and path.is_relative_to(selected)) or
            (phase == 'verification' and path.is_relative_to(destination))
        ):
            swap()
        return result

    def copyfile(source, target):
        result = old_copy(source, target)
        if phase == 'copy' and source.name == 'model.bin':
            swap()
        return result

    monkeypatch.setattr(prepare, 'digest', digest)
    monkeypatch.setattr(prepare.shutil, 'copyfile', copyfile)
    with pytest.raises((ValueError, OSError)):
        prepare.copy_cache('tiny', selected, destination)
    assert foreign is not None
    assert destination.is_dir() and moved.is_dir()
    assert {p.name for p in foreign.iterdir()} == {'keep.txt'}
    assert (foreign / 'keep.txt').read_bytes() == b'unrelated existing data'
    assert (selected / 'model.bin').read_bytes() == b'model.bin'


def test_replacement_during_failed_source_hash_is_preserved(tmp_path, selected, monkeypatch):
    destination, moved = tmp_path / 'portable', tmp_path / 'moved'
    def fail(_):
        replace_root(destination, moved)
        raise OSError('original hashing failure')
    monkeypatch.setattr(prepare, 'digest', fail)
    with pytest.raises(OSError, match='original hashing failure'):
        prepare.copy_cache('tiny', selected, destination)
    assert (destination / 'keep.txt').read_bytes() == b'unrelated existing data'
    assert moved.is_dir()


def test_owned_root_still_cleaned_on_failure(tmp_path, selected, monkeypatch):
    destination = tmp_path / 'portable'
    def fail(_):
        raise OSError('original hashing failure')
    monkeypatch.setattr(prepare, 'digest', fail)
    with pytest.raises(OSError, match='original hashing failure'):
        prepare.copy_cache('tiny', selected, destination)
    assert not destination.exists()


def test_successful_copy_still_verified(tmp_path, selected):
    destination = tmp_path / 'portable'
    assert prepare.copy_cache('tiny', selected, destination) == destination
    copied = prepare.verify_copy('tiny', destination)
    assert {p.name: p.read_bytes() for p in copied.iterdir()} == {
        p.name: p.read_bytes() for p in selected.iterdir()}
