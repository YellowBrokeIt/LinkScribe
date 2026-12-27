"""A copied speech cache needs a vocabulary the native loader can find."""
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / 'distribution/prepare_speech.py'
SPEC = importlib.util.spec_from_file_location('prepare_speech_vocab', SCRIPT)
prepare = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(prepare)
REV = 'a' * 40


def make_snapshot(root, names):
    repo = root / prepare.MODEL_REPOS['tiny']
    snapshot = repo / 'snapshots' / REV
    snapshot.mkdir(parents=True)
    (repo / 'refs').mkdir()
    (repo / 'refs/main').write_text(REV, encoding='ascii')
    for name in (*prepare.REQUIRED, *names):
        (snapshot / name).write_bytes((name + '\n').encode())
    return snapshot


def make_manifest(root, snapshot):
    (root / prepare.COPY_MANIFEST).write_text(json.dumps({
        'format': 1, 'model': 'tiny', 'repo': prepare.MODEL_REPOS['tiny'],
        'revision': REV, 'files': {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in snapshot.iterdir()
        }}), encoding='utf-8')


@pytest.mark.parametrize('name', ['vocabulary.bin', 'vocabulary.bak', 'vocabulary.JSON', 'vocabulary.csv'])
def test_unsupported_vocabulary_alone_is_incomplete(tmp_path, name):
    snapshot = make_snapshot(tmp_path / 'original', [name])
    with pytest.raises(ValueError, match='Incomplete speech model vocabulary'):
        prepare.snapshot_files(snapshot)
    destination = tmp_path / 'portable'
    with pytest.raises(ValueError, match='Incomplete speech model vocabulary'):
        prepare.copy_cache('tiny', snapshot, destination)
    assert not destination.exists()
    assert (snapshot / name).is_file()


@pytest.mark.parametrize('name', ['vocabulary.bin', 'vocabulary.bak'])
def test_old_manifest_with_only_wrong_filename_is_rejected(tmp_path, name):
    root = tmp_path / 'portable'
    snapshot = make_snapshot(root, [name])
    make_manifest(root, snapshot)
    with pytest.raises(ValueError, match='Incomplete speech model vocabulary'):
        prepare.verify_copy('tiny', root)
    result = subprocess.run([sys.executable, str(SCRIPT), '--size', 'tiny',
                             '--verify-copy', str(root)], capture_output=True,
                            text=True, timeout=15)
    assert result.returncode != 0
    assert 'checksums verified' not in result.stdout
    assert (snapshot / name).is_file()


@pytest.mark.parametrize('names', [['vocabulary.txt'], ['vocabulary.json'],
                                  ['vocabulary.txt', 'vocabulary.json'],
                                  ['vocabulary.txt', 'vocabulary.bak']])
def test_supported_and_existing_extra_files_remain_transferable(tmp_path, names):
    snapshot = make_snapshot(tmp_path / 'original', names)
    root = tmp_path / 'portable'
    prepare.copy_cache('tiny', snapshot, root)
    copied = prepare.verify_copy('tiny', root)
    assert {p.name for p in copied.iterdir()} == set(prepare.REQUIRED) | set(names)
    assert all((copied / name).read_bytes() == (snapshot / name).read_bytes()
               for name in names)


def test_empty_recognized_vocabulary_cannot_be_replaced_by_extra(tmp_path):
    snapshot = make_snapshot(tmp_path / 'original', ['vocabulary.json', 'vocabulary.bak'])
    (snapshot / 'vocabulary.json').write_bytes(b'')
    with pytest.raises(ValueError, match='Incomplete speech model vocabulary'):
        prepare.snapshot_files(snapshot)
