"""Portable cache labels must resolve to the requested Faster-Whisper model."""
import importlib.util
import json
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location('prepare_speech_identity', Path(__file__).resolve().parents[1] / 'distribution/prepare_speech.py')
prepare_speech = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(prepare_speech)

REPOSITORIES = {
    'tiny': 'Systran/faster-whisper-tiny',
    'base': 'Systran/faster-whisper-base',
    'small': 'Systran/faster-whisper-small',
    'large-v3-turbo': 'mobiuslabsgmbh/faster-whisper-large-v3-turbo',
}


def make_snapshot(root, repo_id):
    repo = root / ('models--' + repo_id.replace('/', '--'))
    snapshot = repo / 'snapshots' / ('a' * 40)
    snapshot.mkdir(parents=True)
    (repo / 'refs').mkdir()
    (repo / 'refs/main').write_text(snapshot.name, encoding='ascii')
    for name in (*prepare_speech.REQUIRED, 'vocabulary.json'):
        (snapshot / name).write_bytes(name.encode())
    return snapshot


@pytest.mark.parametrize('size', REPOSITORIES)
def test_correct_model_can_be_found_by_offline_hub(tmp_path, size):
    from huggingface_hub import snapshot_download
    snapshot = make_snapshot(tmp_path / 'original', REPOSITORIES[size])
    destination = tmp_path / 'portable'
    prepare_speech.copy_cache(size, snapshot, destination)
    assert prepare_speech.verify_copy(size, destination) == Path(snapshot_download(
        REPOSITORIES[size], cache_dir=destination, local_files_only=True))


@pytest.mark.parametrize('size,other', [('tiny', 'base'), ('base', 'small'), ('small', 'large-v3-turbo'), ('large-v3-turbo', 'tiny')])
def test_copy_rejects_mislabeled_model_before_creating_destination(tmp_path, size, other):
    snapshot = make_snapshot(tmp_path / 'original', REPOSITORIES[other])
    destination = tmp_path / 'portable'
    with pytest.raises(ValueError, match='repository'):
        prepare_speech.copy_cache(size, snapshot, destination)
    assert not destination.exists()
    assert (snapshot / 'model.bin').is_file()


@pytest.mark.parametrize('size,other', [('tiny', 'base'), ('base', 'small'), ('small', 'large-v3-turbo'), ('large-v3-turbo', 'tiny')])
def test_verify_rejects_relabelled_manifest_with_valid_hashes(tmp_path, size, other):
    snapshot = make_snapshot(tmp_path / 'original', REPOSITORIES[other])
    destination = tmp_path / 'portable'
    prepare_speech.copy_cache(other, snapshot, destination)
    manifest_path = destination / prepare_speech.COPY_MANIFEST
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    manifest['model'] = size
    manifest_path.write_text(json.dumps(manifest), encoding='utf-8')
    with pytest.raises(ValueError, match='manifest'):
        prepare_speech.verify_copy(size, destination)
    assert (destination / manifest['repo'] / 'snapshots' / manifest['revision'] / 'model.bin').is_file()
