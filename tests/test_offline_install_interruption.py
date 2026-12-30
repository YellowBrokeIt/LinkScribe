"""Hard-killed installer must not permit partial startup or overwrite prior data."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import zipfile

import pytest
from distribution import linux_bundle as bundle
import desktop_launcher as launcher

pytestmark = pytest.mark.skipif(sys.platform != 'linux' or not shutil.which('ffmpeg'),
                                reason='Linux offline installer and real advisory locks')

MARKER = '.linkscribe-offline-installing'


@pytest.fixture
def candidate(tmp_path):
    root = tmp_path / 'bundle'
    root.mkdir()
    for name in bundle.RUNTIME:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('fixture\n', encoding='utf-8')
    (root / 'requirements.txt').write_text('bundle-probe==1.0\n', encoding='utf-8')
    wheel = root / 'wheels/bundle_probe-1.0-py3-none-any.whl'
    wheel.parent.mkdir()
    info = 'bundle_probe-1.0.dist-info/'
    with zipfile.ZipFile(wheel, 'w') as archive:
        archive.writestr('bundle_probe.py', 'VALUE = 42\n')
        archive.writestr(info + 'METADATA', 'Metadata-Version: 2.1\nName: bundle-probe\nVersion: 1.0\n')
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


def wait_for(path):
    deadline = time.monotonic() + 30
    while not path.exists():
        if time.monotonic() >= deadline:
            pytest.fail(f'timed out waiting for {path.name}')
        time.sleep(.025)


def lock_held(root):
    import fcntl
    with (root / '.startup.lock').open('a+b') as lock:
        try:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
    return False


def test_parent_only_hard_kill_and_retry(candidate, tmp_path, monkeypatch):
    # Actually create the venv. At the first pip command, run a controlled
    # child that inherits exactly the production subprocess arguments and
    # retains the descriptor while a real local pip command is in flight.
    root = Path(bundle.__file__).resolve().parents[1]
    ready, release, finished = (tmp_path / name for name in ('ready', 'release', 'finished'))
    code = '''
from distribution import linux_bundle as b
from pathlib import Path
import subprocess, sys
root, ready, release, finished = map(Path, sys.argv[1:])
original = subprocess.run
wrapper = """
from pathlib import Path
import subprocess, sys, time
ready, release, finished = map(Path, sys.argv[1:4])
ready.touch()
try:
    deadline = time.monotonic() + 30
    while not release.exists() and time.monotonic() < deadline:
        time.sleep(.025)
    subprocess.run(sys.argv[4:], check=True)
finally:
    finished.touch()
"""
def pause_pip(args, **kwargs):
    if args[1:3] == ['-m', 'pip']:
        return original([sys.executable, '-c', wrapper, str(ready), str(release), str(finished), *args], **kwargs)
    return original(args, **kwargs)
b.subprocess.run = pause_pip
b.install(root)
'''
    process = subprocess.Popen([sys.executable, '-c', code, str(candidate), str(ready), str(release), str(finished)], cwd=root)
    try:
        wait_for(ready)
        assert (candidate / '.venv/bin/python').is_file()
        (candidate / '.venv/preserve.txt').write_text('interrupted data')
        process.kill()
        assert process.wait(timeout=10) == -9
        inherited_lock = lock_held(candidate)
    finally:
        release.touch()
        if process.poll() is None:
            process.kill()
            process.wait(timeout=10)
        if ready.exists():
            wait_for(finished)
    deadline = time.monotonic() + 5
    while lock_held(candidate) and time.monotonic() < deadline:
        time.sleep(.025)
    assert inherited_lock, 'startup lock released while installer child was still running'
    assert not lock_held(candidate)
    assert (candidate / '.venv' / MARKER).is_file()
    # A launcher must stop before probing or starting a partial environment.
    monkeypatch.setattr(launcher, 'probe', lambda *a, **k: pytest.fail('partial install reached health probe'))
    with pytest.raises(launcher.LauncherError, match='interrupted'):
        launcher.ensure_server(candidate, startup_timeout=.01)
    python = bundle.install(candidate)
    assert subprocess.check_output([str(python), '-c', 'import bundle_probe; print(bundle_probe.VALUE)']).strip() == b'42'
    assert not (candidate / '.venv' / MARKER).exists()
    recovered = list(candidate.glob('.linkscribe-interrupted-*/.venv/preserve.txt'))
    assert len(recovered) == 1 and recovered[0].read_text() == 'interrupted data'
    assert (candidate / 'data/keep.txt').read_text() == 'keep user data'


@pytest.mark.parametrize('bad_marker', ['absent', 'wrong-identity', 'symlink'])
def test_retry_preserves_unknown_environment(candidate, bad_marker):
    venv = candidate / '.venv'
    venv.mkdir()
    (venv / 'keep.txt').write_text('prior environment')
    marker = venv / MARKER
    if bad_marker == 'wrong-identity':
        marker.write_text('LinkScribe offline installation v1\n0:0\n')
    elif bad_marker == 'symlink':
        marker.symlink_to(candidate / 'data/keep.txt')
    with pytest.raises(FileExistsError):
        bundle.install(candidate)
    assert (venv / 'keep.txt').read_text() == 'prior environment'
    assert not list(candidate.glob('.linkscribe-interrupted-*'))


def test_launcher_blocks_malformed_pending_marker(candidate, monkeypatch):
    venv = candidate / '.venv'
    venv.mkdir()
    (venv / MARKER).symlink_to('absent')
    monkeypatch.setattr(launcher, 'probe', lambda *a, **k: pytest.fail('pending install reached health probe'))
    with pytest.raises(launcher.LauncherError, match='interrupted'):
        launcher.ensure_server(candidate, startup_timeout=.01)


def test_launcher_without_marker_continues(candidate, monkeypatch):
    (candidate / '.venv').mkdir()
    sentinel = object()
    monkeypatch.setattr(launcher, '_ensure_server_locked', lambda *a, **k: sentinel)
    assert launcher.ensure_server(candidate, startup_timeout=.01) is sentinel


def test_retry_preserves_symlinked_environment(candidate):
    venv = candidate / '.venv'
    prior = candidate / 'data/prior'
    prior.mkdir()
    info = prior.stat()
    (prior / MARKER).write_text(f'LinkScribe offline installation v1\n{info.st_dev}:{info.st_ino}\n')
    venv.symlink_to(prior, target_is_directory=True)
    with pytest.raises(FileExistsError):
        bundle.install(candidate)
    assert venv.is_symlink() and (prior / MARKER).is_file()
    assert not list(candidate.glob('.linkscribe-interrupted-*'))
