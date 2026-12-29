"""Portable cache verification must not certify files changed during hashing."""
import importlib.util
import os
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location('prepare_speech_stable_inventory', Path(__file__).resolve().parents[1] / 'distribution/prepare_speech.py')
prepare = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(prepare)


def make_snapshot(root, size='tiny'):
    repo = root / prepare.MODEL_REPOS[size]
    snapshot = repo / 'snapshots' / ('a' * 40)
    snapshot.mkdir(parents=True)
    (repo / 'refs').mkdir()
    (repo / 'refs/main').write_text(snapshot.name, encoding='ascii')
    for name in (*prepare.REQUIRED, 'vocabulary.json'):
        (snapshot / name).write_bytes(name.encode())
    return snapshot


@pytest.mark.parametrize('size', prepare.MODELS)
def test_unchanged_portable_cache(tmp_path, size):
    from huggingface_hub import snapshot_download
    source = make_snapshot(tmp_path / 'original', size)
    root = tmp_path / 'portable'
    prepare.copy_cache(size, source, root)
    snapshot = prepare.verify_copy(size, root)
    alias = prepare.MODEL_REPOS[size].removeprefix('models--').replace('--', '/', 1)
    assert Path(snapshot_download(alias, cache_dir=root, local_files_only=True)) == snapshot
    assert {p.name: p.read_bytes() for p in snapshot.iterdir()} == {
        p.name: p.read_bytes() for p in source.iterdir()}


@pytest.mark.parametrize('change', ['overwrite', 'same_size_replace', 'remove', 'symlink', 'extra', 'manifest'])
def test_change_after_earlier_member_hashed(tmp_path, monkeypatch, change):
    source = make_snapshot(tmp_path / 'original')
    root = tmp_path / 'portable'
    prepare.copy_cache('tiny', source, root)
    snapshot = prepare.verify_copy('tiny', root)
    original = snapshot / 'config.json'
    old = original.read_bytes()
    digest = prepare.digest
    changed = False

    def mutate(path):
        nonlocal changed
        value = digest(path)
        if path.name == 'model.bin' and not changed:
            changed = True
            if change == 'overwrite':
                original.write_bytes(b'wrong configuration')
            elif change == 'same_size_replace':
                replacement = tmp_path / 'replacement'
                replacement.write_bytes(b'X' * len(old))
                info = original.stat()
                os.utime(replacement, ns=(info.st_atime_ns, info.st_mtime_ns))
                os.replace(replacement, original)
            elif change == 'remove':
                original.unlink()
            elif change == 'symlink':
                external = tmp_path / 'external'
                external.write_bytes(old)
                original.unlink()
                try:
                    original.symlink_to(external)
                except OSError:
                    pytest.skip('Symlink creation unavailable')
            elif change == 'extra':
                (snapshot / 'unexpected.txt').write_bytes(b'extra')
            else:
                (root / prepare.COPY_MANIFEST).write_text('{}', encoding='utf-8')
        return value

    monkeypatch.setattr(prepare, 'digest', mutate)
    with pytest.raises(ValueError):
        prepare.verify_copy('tiny', root)
    assert changed
    assert (source / 'config.json').read_bytes() == old
    assert root.is_dir()  # Read-only verification never removes an existing cache.


def test_failed_copy_cleans_only_new_cache(tmp_path, monkeypatch):
    source = make_snapshot(tmp_path / 'original')
    root = tmp_path / 'portable'
    original_bytes = (source / 'config.json').read_bytes()
    digest = prepare.digest
    def mutate(path):
        value = digest(path)
        if path.name == 'model.bin' and path.is_relative_to(root):
            (path.parent / 'config.json').write_bytes(b'wrong configuration')
        return value
    monkeypatch.setattr(prepare, 'digest', mutate)
    with pytest.raises(ValueError):
        prepare.copy_cache('tiny', source, root)
    assert not root.exists()
    assert (source / 'config.json').read_bytes() == original_bytes
