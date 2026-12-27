"""Portable cache verification must agree with the Hub's exact main ref."""
import importlib.util
from pathlib import Path
import subprocess
import sys

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / 'distribution/prepare_speech.py'
SPEC = importlib.util.spec_from_file_location('prepare_speech_main_ref', SCRIPT)
prepare = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(prepare)
REV = 'a' * 40


@pytest.fixture
def portable(tmp_path):
    repo = tmp_path / 'original' / prepare.MODEL_REPOS['tiny']
    snapshot = repo / 'snapshots' / REV
    snapshot.mkdir(parents=True)
    (repo / 'refs').mkdir()
    (repo / 'refs/main').write_bytes(REV.encode('ascii'))
    for name in (*prepare.REQUIRED, 'vocabulary.json'):
        (snapshot / name).write_bytes((name + '\n').encode())
    root = tmp_path / 'portable'
    prepare.copy_cache('tiny', snapshot, root)
    return root, root / repo.name / 'refs/main'


@pytest.mark.parametrize('padding', [b'\n', b'\r\n', b' ', b'\t', b'\v'])
def test_suffix_padding_is_not_a_valid_hub_ref(portable, padding):
    root, ref = portable
    raw = REV.encode('ascii') + padding
    ref.write_bytes(raw)
    with pytest.raises(ValueError, match='Cached main reference'):
        prepare.verify_copy('tiny', root)
    assert ref.read_bytes() == raw


def test_prefix_padding_is_not_a_valid_hub_ref(portable):
    root, ref = portable
    ref.write_bytes(b' ' + REV.encode('ascii'))
    with pytest.raises(ValueError, match='Cached main reference'):
        prepare.verify_copy('tiny', root)


def test_real_cli_and_offline_hub_resolution(portable):
    hub = pytest.importorskip('huggingface_hub')
    root, ref = portable
    args = [sys.executable, str(SCRIPT), '--size', 'tiny', '--verify-copy', str(root)]
    resolve = lambda: Path(hub.snapshot_download('Systran/faster-whisper-tiny',
                                                 cache_dir=root, local_files_only=True))
    assert resolve() == prepare.verify_copy('tiny', root)
    assert subprocess.run(args, capture_output=True, timeout=15).returncode == 0
    ref.write_bytes(REV.encode('ascii') + b'\n')
    with pytest.raises(hub.errors.LocalEntryNotFoundError):
        resolve()
    failed = subprocess.run(args, capture_output=True, text=True, timeout=15)
    assert failed.returncode != 0
    assert 'checksums verified' not in failed.stdout
    ref.write_bytes(REV.encode('ascii'))
    assert resolve() == prepare.verify_copy('tiny', root)


def test_ref_growth_at_open_is_bounded(portable, monkeypatch):
    root, ref = portable
    original_open = Path.open
    reads = []

    class Observed:
        def __init__(self, stream):
            self.stream = stream

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            self.stream.close()

        def read(self, n=-1):
            reads.append(n)
            return self.stream.read(n)

    def grow_on_open(path, *args, **kwargs):
        if path == ref and args and args[0] in ('r', 'rb'):
            with original_open(path, 'wb') as stream:
                stream.write(REV.encode('ascii') + b' ' * 100000)
            return Observed(original_open(path, *args, **kwargs))
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, 'open', grow_on_open)
    with pytest.raises(ValueError, match='Cached main reference'):
        prepare.verify_copy('tiny', root)
    assert reads == [41]


def test_invalid_ref_bytes_rejected(portable):
    root, ref = portable
    ref.write_bytes(b'\xff' * 40)
    with pytest.raises(ValueError, match='Cached main reference'):
        prepare.verify_copy('tiny', root)


def test_exact_ref_still_accepted(portable):
    root, ref = portable
    assert ref.read_bytes() == REV.encode('ascii')
    assert prepare.verify_copy('tiny', root).name == REV
