"""An offline install must never publish an unmarked environment directory."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time
import zipfile

import pytest
from distribution import linux_bundle as bundle

pytestmark = pytest.mark.skipif(sys.platform != 'linux' or not shutil.which('ffmpeg'),
                                reason='Linux offline installation and real process termination')
MARKER = '.linkscribe-offline-installing'
ROOT = Path(bundle.__file__).resolve().parents[1]


@pytest.fixture
def installation(tmp_path):
    root = tmp_path / 'offline install'
    root.mkdir()
    for name in bundle.RUNTIME:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('fixture\n', encoding='utf-8')
    (root / 'requirements.txt').write_text('claim-probe==1.0\n', encoding='utf-8')
    wheel = root / 'wheels/claim_probe-1.0-py3-none-any.whl'
    wheel.parent.mkdir()
    info = 'claim_probe-1.0.dist-info/'
    with zipfile.ZipFile(wheel, 'w') as archive:
        archive.writestr('claim_probe.py', 'VALUE = 42\n')
        archive.writestr(info + 'METADATA', 'Metadata-Version: 2.1\nName: claim-probe\nVersion: 1.0\n')
        archive.writestr(info + 'WHEEL', 'Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n')
        archive.writestr(info + 'RECORD', '\n'.join(name + ',,' for name in archive.namelist()) + '\n' + info + 'RECORD,,\n')
    files = {name: bundle.digest(root / name) for name in bundle.RUNTIME}
    files['wheels/' + wheel.name] = bundle.digest(wheel)
    (root / bundle.MANIFEST).write_text(json.dumps({
        'format': 1, 'commit': 'a' * 40, 'target': bundle.target(), 'files': files,
    }), encoding='utf-8')
    (root / 'data').mkdir()
    (root / 'data/keep.txt').write_text('keep user data')
    return root


PAUSE = '''
from distribution import linux_bundle as b
from pathlib import Path
import subprocess, sys, time
root, ready = map(Path, sys.argv[1:3])
phase = sys.argv[3]
def stop_here():
    ready.touch()
    while True: time.sleep(.025)
original_open = Path.open
original_run = subprocess.run
def pause_open(self, *args, **kwargs):
    if phase == 'before-marker' and self.name == b._INSTALL_MARKER and args == ('xb',):
        stop_here()
    return original_open(self, *args, **kwargs)
def pause_run(args, **kwargs):
    if phase == 'before-venv' and args[1:3] == ['-m', 'venv']:
        stop_here()
    return original_run(args, **kwargs)
Path.open = pause_open
b.subprocess.run = pause_run
b.install(root)
'''


def kill_at(root, ready, phase):
    process = subprocess.Popen([sys.executable, '-c', PAUSE, str(root), str(ready), phase], cwd=ROOT)
    try:
        deadline = time.monotonic() + 15
        while not ready.exists() and process.poll() is None and time.monotonic() < deadline:
            time.sleep(.025)
        assert ready.exists(), 'installer did not reach controlled interruption point'
        process.kill()
        assert process.wait(timeout=5) == -9
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=5)


def assert_retry(root):
    python = bundle.install(root)
    assert subprocess.check_output([str(python), '-c', 'import claim_probe; print(claim_probe.VALUE)']).strip() == b'42'
    assert not (root / '.venv' / MARKER).exists()
    assert (root / 'data/keep.txt').read_text() == 'keep user data'


@pytest.mark.parametrize('previous', [False, True])
def test_killed_before_marker_is_written_can_retry(installation, tmp_path, previous):
    root = installation
    if previous:
        venv = root / '.venv'
        venv.mkdir()
        (venv / MARKER).write_bytes(bundle._marker_contents(venv.lstat()))
        (venv / 'preserve.txt').write_text('previous interrupted data')
    kill_at(root, tmp_path / 'ready', 'before-marker')
    # No unmarked environment may be published. Retry must be automatic, not
    # ask the user to delete an unknown environment.
    published = root / '.venv'
    assert not published.exists() or bundle._is_interrupted_install(published)
    assert_retry(root)
    if previous:
        recovered = list(root.glob('.linkscribe-interrupted-*/.venv/preserve.txt'))
        assert len(recovered) == 1 and recovered[0].read_text() == 'previous interrupted data'


def test_killed_after_publication_keeps_identity_and_can_retry(installation, tmp_path):
    root = installation
    kill_at(root, tmp_path / 'ready', 'before-venv')
    venv = root / '.venv'
    assert bundle._is_interrupted_install(venv)
    (venv / 'preserve.txt').write_text('interrupted directory data')
    assert_retry(root)
    recovered = list(root.glob('.linkscribe-interrupted-*/.venv/preserve.txt'))
    assert len(recovered) == 1 and recovered[0].read_text() == 'interrupted directory data'


def test_unknown_existing_environment_is_untouched(installation):
    root = installation
    venv = root / '.venv'
    venv.mkdir()
    inode = venv.stat().st_ino
    with pytest.raises(FileExistsError):
        bundle.install(root)
    assert venv.stat().st_ino == inode and not list(venv.iterdir())
    assert not list(root.glob('.linkscribe-interrupted-*'))


def test_unexpected_empty_target_at_publication_is_preserved(installation, monkeypatch):
    root = installation
    venv = root / '.venv'
    original = bundle._publish_install_directory
    inodes = []

    def competing_directory(staged, destination):
        assert bundle._is_interrupted_install(staged)
        destination.mkdir()
        inodes.append(destination.stat().st_ino)
        return original(staged, destination)

    monkeypatch.setattr(bundle, '_publish_install_directory', competing_directory)
    with pytest.raises(FileExistsError):
        bundle.install(root)
    assert venv.stat().st_ino == inodes[0] and not list(venv.iterdir())
    assert not list(root.glob('.linkscribe-claim-*'))
    assert (root / 'data/keep.txt').read_text() == 'keep user data'


def test_portable_publication_without_renameat2(installation, monkeypatch):
    import ctypes
    from types import SimpleNamespace
    root = installation
    # Exercise the fallback without assuming a particular Linux libc.
    monkeypatch.setattr(ctypes, 'CDLL', lambda *args, **kwargs: SimpleNamespace())
    venv = bundle._claim_install_environment(root)
    assert bundle._is_interrupted_install(venv)
    assert not list(root.glob('.linkscribe-claim-*'))
    staging = root / 'another-staged-dir'
    staging.mkdir()
    inode = venv.stat().st_ino
    with pytest.raises(FileExistsError):
        bundle._publish_install_directory(staging, venv)
    assert staging.is_dir() and venv.stat().st_ino == inode
