"""Portable cache transfer must verify the selected source, not its own output."""
import importlib.util
import json
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location('prepare_speech', Path(__file__).resolve().parents[1] / 'distribution/prepare_speech.py')
prepare = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(prepare)


@pytest.fixture
def selected(tmp_path):
    repo = tmp_path / 'original' / prepare.MODEL_REPOS['tiny']
    snapshot = repo / 'snapshots' / ('a' * 40)
    snapshot.mkdir(parents=True)
    (repo / 'refs').mkdir()
    (repo / 'refs/main').write_text(snapshot.name, encoding='ascii')
    for name in (*prepare.REQUIRED, 'vocabulary.json', 'preprocessor_config.json'):
        (snapshot / name).write_bytes((name + '\n').encode())
    return snapshot


@pytest.mark.parametrize('defect', ['destination', 'source', 'reference', 'inventory'])
def test_copy_rejects_changed_bytes_or_revision(tmp_path, selected, monkeypatch, defect):
    destination = tmp_path / 'portable'
    original = prepare.shutil.copyfile
    before = {p.name: p.read_bytes() for p in selected.iterdir()}

    def corrupt(source, target):
        if source.name == 'model.bin' and defect == 'source':
            source.write_bytes(b'changed source weights')
        result = original(source, target)
        if source.name == 'model.bin' and defect == 'destination':
            target.write_bytes(b'corrupted transfer')
        if source.name == 'model.bin' and defect == 'reference':
            (selected.parent.parent / 'refs/main').write_text('b' * 40, encoding='ascii')
        if source.name == 'model.bin' and defect == 'inventory':
            (selected / 'vocabulary.extra').write_bytes(b'new vocabulary')
        return result

    monkeypatch.setattr(prepare.shutil, 'copyfile', corrupt)
    with pytest.raises(ValueError, match='integrity|reference|inventory'):
        prepare.copy_cache('tiny', selected, destination)
    assert not destination.exists()
    after = {p.name: p.read_bytes() for p in selected.iterdir()}
    if defect == 'source':
        before['model.bin'] = b'changed source weights'
    if defect == 'inventory':
        before['vocabulary.extra'] = b'new vocabulary'
    assert after == before  # Only the injected external write is allowed.
    assert (selected.parent.parent / 'refs/main').read_text() == (
        'b' * 40 if defect == 'reference' else selected.name)


def test_copy_manifest_records_original_bytes(tmp_path, selected):
    expected = {p.name: prepare.digest(p) for p in selected.iterdir()}
    destination = tmp_path / 'portable'
    prepare.copy_cache('tiny', selected, destination)
    manifest = json.loads((destination / prepare.COPY_MANIFEST).read_text())
    assert manifest['files'] == expected
    copied = prepare.verify_copy('tiny', destination)
    assert {p.name: prepare.digest(p) for p in copied.iterdir()} == expected
