"""A setup success must identify the snapshot that the next launch resolves."""
import importlib.util
import os
from pathlib import Path
import sys
import types

import pytest
from huggingface_hub import snapshot_download
from huggingface_hub.errors import LocalEntryNotFoundError

SPEC = importlib.util.spec_from_file_location('prepare_speech_identity', Path(__file__).resolve().parents[1] / 'distribution/prepare_speech.py')
prepare = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(prepare)
REV = 'a' * 40


def make_cache(root, size='tiny'):
    repo = root / prepare.MODEL_REPOS[size]
    snapshot = repo / 'snapshots' / REV
    snapshot.mkdir(parents=True)
    ref = repo / 'refs/main'
    ref.parent.mkdir()
    ref.write_text(REV, encoding='ascii')
    for name in (*prepare.REQUIRED, 'vocabulary.json'):
        (snapshot / name).write_bytes(name.encode())
    return snapshot, ref


def resolve(root, size):
    repo = prepare.MODEL_REPOS[size].removeprefix('models--').replace('--', '/', 1)
    return Path(snapshot_download(repo, cache_dir=root, local_files_only=True))


def wire(monkeypatch, fn):
    package = types.ModuleType('faster_whisper')
    utils = types.ModuleType('faster_whisper.utils')
    utils.download_model = fn
    monkeypatch.setitem(sys.modules, 'faster_whisper', package)
    monkeypatch.setitem(sys.modules, 'faster_whisper.utils', utils)
    monkeypatch.setenv('HF_HUB_OFFLINE', '1')


@pytest.mark.parametrize('size', prepare.MODELS)
def test_ordinary_offline_resolution(tmp_path, monkeypatch, size):
    snapshot, ref = make_cache(tmp_path, size)
    def download(alias, *, local_files_only):
        assert alias == size and local_files_only
        return str(resolve(tmp_path, alias))
    wire(monkeypatch, download)
    assert prepare.prepare(size, check_only=True) == snapshot
    assert ref.read_text() == REV


@pytest.mark.parametrize('change', ['missing', 'new_revision', 'padding'])
@pytest.mark.parametrize('check_only', [False, True])
def test_ref_changed_after_hub_resolution(tmp_path, monkeypatch, change, check_only):
    snapshot, ref = make_cache(tmp_path)
    def download(alias, *, local_files_only):
        assert local_files_only == check_only
        chosen = resolve(tmp_path, alias)
        if change == 'missing':
            ref.unlink()
        else:
            ref.write_text('b' * 40 if change == 'new_revision' else REV + '\n')
        return str(chosen)
    wire(monkeypatch, download)
    with pytest.raises(ValueError, match='Cached main reference'):
        prepare.prepare('tiny', check_only=check_only)
    with pytest.raises(LocalEntryNotFoundError):
        resolve(tmp_path, 'tiny')
    assert all(p.is_file() for p in snapshot.iterdir())
    assert not ref.exists() if change == 'missing' else ref.read_text() != REV


def test_other_alias_is_not_ready(tmp_path, monkeypatch):
    snapshot, _ = make_cache(tmp_path, 'base')
    wire(monkeypatch, lambda *args, **kw: str(resolve(tmp_path, 'base')))
    with pytest.raises(ValueError, match='Cached repository does not match'):
        prepare.prepare('tiny', check_only=True)
    assert snapshot.is_dir()


def test_noncanonical_snapshot_is_not_ready(tmp_path, monkeypatch):
    snapshot, _ = make_cache(tmp_path)
    wrong = snapshot.parent / 'noncanonical'
    snapshot.rename(wrong)
    wire(monkeypatch, lambda *args, **kw: str(wrong))
    with pytest.raises(ValueError, match='standard Hub model snapshot'):
        prepare.prepare('tiny', check_only=True)
    assert wrong.is_dir()


@pytest.mark.parametrize('change', ['missing', 'new_revision', 'padding'])
def test_portable_ref_changed_during_hash_verification(tmp_path, monkeypatch, change):
    snapshot, _ = make_cache(tmp_path / 'original')
    root = tmp_path / 'portable'
    prepare.copy_cache('tiny', snapshot, root)
    copied = resolve(root, 'tiny')
    ref = copied.parent.parent / 'refs/main'
    digest = prepare.digest
    def change_during_digest(path):
        value = digest(path)
        if path.name == 'model.bin':
            if change == 'missing':
                ref.unlink()
            else:
                ref.write_text('b' * 40 if change == 'new_revision' else REV + '\n')
        return value
    monkeypatch.setattr(prepare, 'digest', change_during_digest)
    with pytest.raises(ValueError, match='Cached main reference'):
        prepare.verify_copy('tiny', root)
    with pytest.raises(LocalEntryNotFoundError):
        resolve(root, 'tiny')
    assert copied.is_dir()
