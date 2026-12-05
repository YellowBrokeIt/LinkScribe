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


@pytest.fixture
def model(tmp_path, monkeypatch):
    snapshot = tmp_path / 'snapshot'
    snapshot.mkdir()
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
    return snapshot, calls


def test_prepare_respects_existing_offline_setting(model, monkeypatch):
    snapshot, calls = model
    monkeypatch.setenv('HF_HUB_OFFLINE', '1')
    assert prepare_speech.prepare('small') == snapshot
    assert calls == [('small', False, '1')]


def test_check_only_is_explicitly_offline(model, monkeypatch):
    snapshot, calls = model
    # Ensure pytest restores the environment after prepare sets the flag.
    monkeypatch.setenv('HF_HUB_OFFLINE', '0')
    assert prepare_speech.prepare('tiny', check_only=True) == snapshot
    assert calls == [('tiny', True, '1')]


@pytest.mark.parametrize('name', ['config.json', 'model.bin', 'tokenizer.json', 'vocabulary.json'])
@pytest.mark.parametrize('defect', ['missing', 'empty'])
def test_partial_snapshot_is_rejected(model, name, defect):
    snapshot, _ = model
    if defect == 'missing':
        (snapshot / name).unlink()
    else:
        (snapshot / name).write_bytes(b'')
    with pytest.raises(ValueError, match='Incomplete speech model'):
        prepare_speech.prepare('base')


def test_hub_style_cache_symlink_is_supported(model):
    snapshot, _ = model
    actual = snapshot.parent / 'blob'
    actual.write_bytes(b'weights')
    (snapshot / 'model.bin').unlink()
    (snapshot / 'model.bin').symlink_to(actual)
    assert prepare_speech.prepare('large-v3-turbo') == snapshot


def test_unsupported_model_rejected_before_hub_access(model):
    _, calls = model
    with pytest.raises(ValueError, match='Unsupported'):
        prepare_speech.prepare('arbitrary/repository')
    assert calls == []
