"""Portable speech cache verification must not accept ambiguous manifests."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / 'distribution/prepare_speech.py'
SPEC = importlib.util.spec_from_file_location('prepare_speech_manifest_admission', SCRIPT)
prepare = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(prepare)


@pytest.fixture
def portable(tmp_path):
    repo = tmp_path / 'original' / prepare.MODEL_REPOS['tiny']
    snapshot = repo / 'snapshots' / ('a' * 40)
    snapshot.mkdir(parents=True)
    (repo / 'refs').mkdir()
    (repo / 'refs/main').write_text(snapshot.name, encoding='ascii')
    for name in (*prepare.REQUIRED, 'vocabulary.json', 'preprocessor_config.json'):
        (snapshot / name).write_bytes((name + '\n').encode())
    destination = tmp_path / 'portable'
    prepare.copy_cache('tiny', snapshot, destination)
    return destination, destination / prepare.COPY_MANIFEST


@pytest.mark.parametrize('defect', ['duplicate_model', 'duplicate_files', 'escaped_duplicate',
                                    'nested_duplicate', 'boolean_format', 'float_format',
                                    'nan', 'infinity', 'negative_infinity', 'overflow', 'deep'])
def test_ambiguous_manifest_fails_closed(portable, defect):
    root, manifest = portable
    raw = manifest.read_text(encoding='utf-8')
    original = json.loads(raw)
    if defect == 'duplicate_model':
        raw = raw.replace('{', '{"model":"small",', 1)
    elif defect == 'duplicate_files':
        raw = raw.replace('{', '{"files":{},', 1)
    elif defect == 'escaped_duplicate':
        raw = raw.replace('"files": {', '"files": {"model\\u002ebin":"' + '0'*64 + '",', 1)
    elif defect == 'nested_duplicate':
        raw = raw.replace('{', '{"metadata":{"x":1,"x":2},', 1)
    elif defect in ('boolean_format', 'float_format'):
        original['format'] = True if defect == 'boolean_format' else 1.0
        raw = json.dumps(original)
    elif defect == 'deep':
        raw = raw.replace('{', '{"metadata":' + '['*2000 + '0' + ']'*2000 + ',', 1)
    else:
        constant = {'nan':'NaN', 'infinity':'Infinity', 'negative_infinity':'-Infinity', 'overflow':'1e999'}[defect]
        raw = raw.replace('{', '{"metadata":' + constant + ',', 1)
    manifest.write_text(raw, encoding='utf-8')
    before = {p: p.read_bytes() for p in root.rglob('*') if p.is_file()}
    with pytest.raises(ValueError, match='Invalid portable speech cache manifest'):
        prepare.verify_copy('tiny', root)
    assert {p: p.read_bytes() for p in before} == before


def test_real_cli_rejects_duplicate_then_accepts_original(portable):
    root, manifest = portable
    original = manifest.read_bytes()
    args = [sys.executable, str(SCRIPT), '--size', 'tiny', '--verify-copy', str(root)]
    manifest.write_bytes(original.replace(b'{', b'{"model":"small",', 1))
    failed = subprocess.run(args, capture_output=True, text=True, timeout=15)
    assert failed.returncode != 0
    assert 'checksums verified' not in failed.stdout
    manifest.write_bytes(original)
    passed = subprocess.run(args, capture_output=True, text=True, timeout=15)
    assert passed.returncode == 0, passed.stderr
    assert 'checksums verified' in passed.stdout


def test_valid_metadata_remains_supported(portable):
    root, manifest = portable
    data = json.loads(manifest.read_text(encoding='utf-8'))
    data['metadata'] = {'label': 'Ελληνικά', 'format_note': 1.25, 'flags': [True, None]}
    manifest.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
    assert prepare.verify_copy('tiny', root).name == 'a'*40


def test_invalid_utf8_and_oversized_manifest(portable):
    root, manifest = portable
    for payload in (b'\xff', b' ' * 65537):
        manifest.write_bytes(payload)
        with pytest.raises(ValueError):
            prepare.verify_copy('tiny', root)


def test_manifest_growth_after_stat_is_rejected(portable, monkeypatch):
    root, manifest = portable
    raw = manifest.read_bytes()
    original_open = Path.open

    def grow_on_open(path, *args, **kwargs):
        if path == manifest and args and args[0] in ('r', 'rb'):
            with original_open(path, 'wb') as stream:
                stream.write(raw + b' ' * 65537)
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, 'open', grow_on_open)
    with pytest.raises(ValueError, match='Invalid portable speech cache manifest'):
        prepare.verify_copy('tiny', root)
