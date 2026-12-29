"""Offline cache preparation controls; no external model access in unit tests."""
import importlib.util
import os
from pathlib import Path
import sys
import types

import pytest

SPEC = importlib.util.spec_from_file_location('prepare_speech', Path(__file__).resolve().parents[1] / 'distribution/prepare_speech.py')
prepare_speech = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(prepare_speech)


@pytest.fixture(params=prepare_speech.MODELS)
def model(tmp_path, monkeypatch, request):
    size = request.param
    repo = tmp_path / prepare_speech.MODEL_REPOS[size]
    snapshot = repo / 'snapshots' / ('a' * 40)
    snapshot.mkdir(parents=True)
    (repo / 'refs').mkdir()
    (repo / 'refs/main').write_text(snapshot.name, encoding='ascii')
    for name in (*prepare_speech.REQUIRED, 'vocabulary.json'):
        (snapshot / name).write_bytes(b'fixture')
    calls = []
    def download(size, *, local_files_only):
        calls.append((size, local_files_only, os.environ.get('HF_HUB_OFFLINE')))
        return str(snapshot)
    package = types.ModuleType('faster_whisper')
    utils = types.ModuleType('faster_whisper.utils')
    utils.download_model = download
    monkeypatch.setitem(sys.modules, 'faster_whisper', package)
    monkeypatch.setitem(sys.modules, 'faster_whisper.utils', utils)
    monkeypatch.delenv('HF_HUB_OFFLINE', raising=False)
    return snapshot, calls, size


def test_prepare_respects_existing_offline_setting(model, monkeypatch):
    snapshot, calls, size = model
    monkeypatch.setenv('HF_HUB_OFFLINE', '1')
    assert prepare_speech.prepare(size) == snapshot
    assert calls == [(size, False, '1')]


def test_check_only_is_explicitly_offline(model, monkeypatch):
    snapshot, calls, size = model
    # Ensure pytest restores the environment after prepare sets the flag.
    monkeypatch.setenv('HF_HUB_OFFLINE', '0')
    assert prepare_speech.prepare(size, check_only=True) == snapshot
    assert calls == [(size, True, '1')]


@pytest.mark.parametrize('name', ['config.json', 'model.bin', 'tokenizer.json', 'vocabulary.json'])
@pytest.mark.parametrize('defect', ['missing', 'empty'])
def test_partial_snapshot_is_rejected(model, name, defect):
    snapshot, _, size = model
    if defect == 'missing':
        (snapshot / name).unlink()
    else:
        (snapshot / name).write_bytes(b'')
    with pytest.raises(ValueError, match='Incomplete speech model'):
        prepare_speech.prepare(size)


def test_hub_style_cache_symlink_is_supported(model):
    snapshot, _, size = model
    actual = snapshot.parent / 'blob'
    actual.write_bytes(b'weights')
    (snapshot / 'model.bin').unlink()
    (snapshot / 'model.bin').symlink_to(actual)
    assert prepare_speech.prepare(size) == snapshot


def test_unsupported_model_rejected_before_hub_access(model):
    _, calls, _ = model
    with pytest.raises(ValueError, match='Unsupported'):
        prepare_speech.prepare('arbitrary/repository')
    assert calls == []


@pytest.fixture
def hub_snapshot(tmp_path):
    repo = tmp_path / 'original' / 'models--Systran--faster-whisper-tiny'
    snapshot = repo / 'snapshots' / ('a' * 40)
    snapshot.mkdir(parents=True)
    (repo / 'refs').mkdir()
    (repo / 'refs/main').write_text(snapshot.name, encoding='ascii')
    for name in (*prepare_speech.REQUIRED, 'vocabulary.json', 'preprocessor_config.json'):
        (snapshot / name).write_bytes(name.encode())
    # Normal Hub blob symlink where supported; Windows may use regular files.
    if sys.platform != 'win32':
        blob = repo / 'blobs' / 'weights'
        blob.parent.mkdir()
        blob.write_bytes(b'actual synthetic weights')
        (snapshot / 'model.bin').unlink()
        (snapshot / 'model.bin').symlink_to(blob)
    return snapshot


def test_copy_is_independent_and_real_hub_can_find_it(tmp_path, hub_snapshot):
    from huggingface_hub import snapshot_download
    import shutil
    destination = tmp_path / 'portable'
    assert prepare_speech.copy_cache('tiny', hub_snapshot, destination) == destination
    copied = prepare_speech.verify_copy('tiny', destination)
    assert all(not path.is_symlink() for path in copied.iterdir())
    assert {p.name: p.read_bytes() for p in copied.iterdir()} == {
        p.name: p.read_bytes() for p in hub_snapshot.iterdir()}
    shutil.rmtree(hub_snapshot.parent.parent.parent)
    assert Path(snapshot_download('Systran/faster-whisper-tiny', cache_dir=destination,
                                  local_files_only=True)) == copied
    assert prepare_speech.verify_copy('tiny', destination) == copied


@pytest.mark.parametrize('defect', ['weights', 'ref', 'missing', 'extra', 'wrong_model', 'manifest'])
def test_copy_verification_rejects_damage(tmp_path, hub_snapshot, defect):
    destination = tmp_path / 'portable'
    prepare_speech.copy_cache('tiny', hub_snapshot, destination)
    copied = prepare_speech.verify_copy('tiny', destination)
    size = 'tiny'
    if defect == 'weights':
        (copied / 'model.bin').write_bytes(b'wrong')
    elif defect == 'ref':
        (copied.parent.parent / 'refs/main').write_text('b' * 40)
    elif defect == 'missing':
        (copied / 'tokenizer.json').unlink()
    elif defect == 'extra':
        (copied / 'unexpected.txt').write_text('extra')
    elif defect == 'wrong_model':
        size = 'small'
    else:
        (destination / prepare_speech.COPY_MANIFEST).write_text('[]')
    with pytest.raises(ValueError):
        prepare_speech.verify_copy(size, destination)


def test_existing_destination_and_original_cache_preserved(tmp_path, hub_snapshot):
    destination = tmp_path / 'existing'
    destination.mkdir()
    (destination / 'keep').write_text('preserved')
    with pytest.raises(FileExistsError):
        prepare_speech.copy_cache('tiny', hub_snapshot, destination)
    assert (destination / 'keep').read_text() == 'preserved'
    with pytest.raises(ValueError, match='outside the source'):
        prepare_speech.copy_cache('tiny', hub_snapshot, hub_snapshot / 'nested')
    assert not (hub_snapshot / 'nested').exists()
    assert (hub_snapshot / 'model.bin').is_file()


def test_failed_copy_removes_only_new_destination(tmp_path, hub_snapshot, monkeypatch):
    destination = tmp_path / 'failed'
    def fail(source, target):
        target.write_bytes(b'partial')
        raise OSError('controlled write failure')
    monkeypatch.setattr(prepare_speech.shutil, 'copyfile', fail)
    with pytest.raises(OSError, match='controlled'):
        prepare_speech.copy_cache('tiny', hub_snapshot, destination)
    assert not destination.exists()
    assert (hub_snapshot / 'model.bin').is_file()
