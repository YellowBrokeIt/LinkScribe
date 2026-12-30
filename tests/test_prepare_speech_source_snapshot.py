"""A portable cache must not mix source generations during its checksum scan."""
from pathlib import Path

import pytest
from distribution import prepare_speech as speech


@pytest.fixture(params=['regular', 'hub_blob'])
def snapshot(tmp_path, request):
    repo = tmp_path / 'hub' / speech.MODEL_REPOS['tiny']
    snap = repo / 'snapshots' / ('a' * 40)
    snap.mkdir(parents=True)
    (repo / 'refs').mkdir()
    (repo / 'refs/main').write_text(snap.name, encoding='ascii')
    for name in (*speech.REQUIRED, 'vocabulary.json', 'preprocessor_config.json'):
        (snap / name).write_bytes(name.encode())
    if request.param == 'hub_blob':
        blob = repo / 'blobs' / 'weights'
        blob.parent.mkdir()
        blob.write_bytes((snap / 'model.bin').read_bytes())
        (snap / 'model.bin').unlink()
        try:
            (snap / 'model.bin').symlink_to(blob)
        except OSError:
            pytest.skip('Hub symlink creation unavailable')
    return snap


def test_mutated_later_member_during_checksum_is_not_certified(snapshot, tmp_path, monkeypatch):
    destination = tmp_path / 'portable'
    original_digest = speech.digest
    def digest(path):
        result = original_digest(path)
        if path == snapshot / 'config.json':
            (snapshot / 'model.bin').write_bytes(b'changed generation of weights')
        return result
    monkeypatch.setattr(speech, 'digest', digest)
    with pytest.raises(ValueError, match='changed during'):
        speech.copy_cache('tiny', snapshot, destination)
    assert not destination.exists()
    assert (snapshot / 'model.bin').read_bytes() == b'changed generation of weights'


def test_source_replaced_after_member_copy_is_not_certified(snapshot, tmp_path, monkeypatch):
    destination = tmp_path / 'portable'
    original_copy = speech.shutil.copyfile
    def copyfile(source, target):
        result = original_copy(source, target)
        if source == snapshot / 'config.json':
            source.write_bytes(b'changed configuration after copying')
        return result
    monkeypatch.setattr(speech.shutil, 'copyfile', copyfile)
    with pytest.raises(ValueError, match='changed during'):
        speech.copy_cache('tiny', snapshot, destination)
    assert not destination.exists()
    assert (snapshot / 'config.json').read_bytes() == b'changed configuration after copying'


def test_existing_destination_rejects_before_reading_weights(snapshot, tmp_path, monkeypatch):
    destination = tmp_path / 'portable'
    destination.mkdir()
    (destination / 'keep').write_bytes(b'existing user data')
    def digest(_):
        pytest.fail('A conflicting destination must not read model weights')
    monkeypatch.setattr(speech, 'digest', digest)
    with pytest.raises(FileExistsError):
        speech.copy_cache('tiny', snapshot, destination)
    assert (destination / 'keep').read_bytes() == b'existing user data'


def test_stable_snapshot_remains_resolvable_offline(snapshot, tmp_path):
    from huggingface_hub import snapshot_download
    destination = tmp_path / 'portable'
    speech.copy_cache('tiny', snapshot, destination)
    copy = speech.verify_copy('tiny', destination)
    assert Path(snapshot_download('Systran/faster-whisper-tiny', cache_dir=destination,
                                  local_files_only=True)) == copy
    assert {p.name: p.read_bytes() for p in copy.iterdir()} == {
        p.name: p.read_bytes() for p in snapshot.iterdir()}
