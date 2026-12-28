"""Exercise the actual Linux source shell with controlled dependency commands."""
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time
import zipfile

import pytest

if sys.platform == 'linux':
    import fcntl

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(sys.platform != 'linux' or not shutil.which('flock'),
                                reason='Linux flock process controls')


def wait_for(predicate, timeout=5):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(.02)
    pytest.fail('fixture did not reach expected state')


@pytest.fixture
def source(tmp_path):
    root = tmp_path / 'source with spaces'
    root.mkdir()
    shutil.copyfile(ROOT / 'start_linux.sh', root / 'start_linux.sh')
    shim = tmp_path / 'bin'
    shim.mkdir()
    # The real kernel flock command is used; the wrapper only marks attempts.
    lock = shim / 'flock'
    lock.write_text('#!/bin/sh\ntouch "$FIXTURE/$RUN.lock"\nexec "$REAL_FLOCK" "$@"\n')
    lock.chmod(0o755)
    python = root / '.venv/bin/python'
    python.parent.mkdir(parents=True)
    python.write_text('''#!/bin/sh
case "$1" in
-c) exit 3 ;;
-m)
  touch "$FIXTURE/$RUN.pip"
  while [ ! -e "$FIXTURE/$RUN.release" ]; do sleep .02; done
  exit "${PIP_STATUS:-0}"
  ;;
desktop_launcher.py)
  if [ -e /proc/$$/fd/9 ]; then exit 93; fi
  touch "$FIXTURE/$RUN.launch"
  ;;
*) exit 92 ;;
esac
''')
    python.chmod(0o755)
    env = dict(os.environ, PATH=str(shim) + os.pathsep + os.environ['PATH'],
               FIXTURE=str(tmp_path), REAL_FLOCK=shutil.which('flock'))
    return root, tmp_path, env


def spawn(source, run, **settings):
    root, _, env = source
    return subprocess.Popen(['bash', str(root / 'start_linux.sh')], cwd=root.parent,
                            env=dict(env, RUN=run, **settings), start_new_session=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


def cleanup(*processes):
    for process in processes:
        if process is not None:
            if process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            process.communicate(timeout=5)


def test_source_pip_runs_do_not_overlap(source):
    _, marks, _ = source
    first = spawn(source, 'first')
    second = None
    try:
        wait_for(lambda: (marks / 'first.pip').exists())
        second = spawn(source, 'second')
        wait_for(lambda: (marks / 'second.lock').exists() or (marks / 'second.pip').exists())
        assert not (marks / 'second.pip').exists(), 'second pip entered before first finished'
        (marks / 'first.release').touch()
        wait_for(lambda: (marks / 'second.pip').exists())
        (marks / 'second.release').touch()
        for process in (first, second):
            out, _ = process.communicate(timeout=5)
            assert process.returncode == 0, out
        assert (marks / 'first.launch').exists() and (marks / 'second.launch').exists()
    finally:
        cleanup(first, second)


def test_source_preparation_respects_desktop_startup_lock(source):
    root, marks, _ = source
    process = None
    try:
        with (root / '.startup.lock').open('a+b') as handle:
            fcntl.flock(handle, fcntl.LOCK_EX)
            process = spawn(source, 'source')
            wait_for(lambda: (marks / 'source.lock').exists() or (marks / 'source.pip').exists())
            assert not (marks / 'source.pip').exists(), 'pip ran while startup lock was held'
        wait_for(lambda: (marks / 'source.pip').exists())
        (marks / 'source.release').touch()
        out, _ = process.communicate(timeout=5)
        assert process.returncode == 0, out
        assert (marks / 'source.launch').exists()
    finally:
        cleanup(process)


def test_pip_failure_releases_lock_without_starting(source):
    root, marks, _ = source
    (marks / 'failure.release').touch()
    process = spawn(source, 'failure', PIP_STATUS='27')
    try:
        out, _ = process.communicate(timeout=5)
        assert process.returncode == 27, out
        assert not (marks / 'failure.launch').exists()
        with (root / '.startup.lock').open('a+b') as handle:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    finally:
        cleanup(process)


def test_offline_bundle_never_acquires_install_lock(source):
    root, marks, _ = source
    (root / 'bundle-manifest.json').write_text('{}')
    process = spawn(source, 'bundle')
    try:
        out, _ = process.communicate(timeout=5)
        assert process.returncode == 0, out
        assert (marks / 'bundle.launch').exists()
        assert not (marks / 'bundle.lock').exists()
        assert not (marks / 'bundle.pip').exists()
    finally:
        cleanup(process)


def test_failed_lock_never_runs_pip_or_launcher(source):
    root, marks, env = source
    lock = Path(env['PATH'].split(os.pathsep)[0]) / 'flock'
    lock.write_text('#!/bin/sh\nexit 1\n')
    (marks / 'contended.release').touch()
    process = spawn(source, 'contended')
    try:
        out, _ = process.communicate(timeout=5)
        assert process.returncode == 1, out
        assert 'holds the lock, or locking failed' in out
        assert not (marks / 'contended.pip').exists()
        assert not (marks / 'contended.launch').exists()
        with (root / '.startup.lock').open('a+b') as handle:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    finally:
        cleanup(process)


def test_concurrent_fresh_source_install_with_actual_local_pip(tmp_path):
    # Install a tiny local wheel with real venv/pip, never the network or
    # LinkScribe's model dependencies. The post-install entry is a test shim.
    root = tmp_path / 'fresh source'
    root.mkdir()
    shutil.copyfile(ROOT / 'start_linux.sh', root / 'start_linux.sh')
    wheel = root / 'linkscribe_fixture-1.0-py3-none-any.whl'
    with zipfile.ZipFile(wheel, 'w') as archive:
        archive.writestr('linkscribe_fixture.py', 'VALUE = 42\n')
        archive.writestr('linkscribe_fixture-1.0.dist-info/METADATA',
                         'Metadata-Version: 2.1\nName: linkscribe-fixture\nVersion: 1.0\n')
        archive.writestr('linkscribe_fixture-1.0.dist-info/WHEEL',
                         'Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n')
        archive.writestr('linkscribe_fixture-1.0.dist-info/RECORD', '')
    (root / 'requirements.txt').write_text('./' + wheel.name + '\n')
    (root / 'desktop_launcher.py').write_text(
        'class LauncherError(Exception): pass\ndef probe(root): return False\n'
        'if __name__ == "__main__":\n'
        '    from linkscribe_fixture import VALUE\n    assert VALUE == 42\n    print("installed fixture ok")\n')
    shim = tmp_path / 'bin'
    shim.mkdir()
    system_python = shim / 'python3'
    system_python.write_text('#!/usr/bin/env python\nimport os, sys\n'
                             'if sys.argv[1:3] == ["-m", "venv"]:\n'
                             '    with open(os.environ["VENV_LOG"], "a") as log: log.write("venv\\n")\n'
                             'os.execv(sys.executable, [sys.executable, *sys.argv[1:]])\n')
    # Use the same interpreter as the tests, including its venv support.
    system_python.write_text(system_python.read_text().replace('#!/usr/bin/env python', '#!' + sys.executable))
    system_python.chmod(0o755)
    env = dict(os.environ, PATH=str(shim) + os.pathsep + os.environ['PATH'],
               VENV_LOG=str(root / 'venv.log'), PIP_NO_INDEX='1', PIP_DISABLE_PIP_VERSION_CHECK='1')
    first = spawn((root, tmp_path, env), 'first')
    second = spawn((root, tmp_path, env), 'second')
    try:
        for process in (first, second):
            out, _ = process.communicate(timeout=60)
            assert process.returncode == 0, out
            assert 'installed fixture ok' in out
        assert (root / 'venv.log').read_text().splitlines() == ['venv']
        checked = subprocess.run([str(root / '.venv/bin/python'), '-m', 'pip', 'check'],
                                 cwd=root, env=env, capture_output=True, text=True, timeout=15)
        assert checked.returncode == 0, checked.stdout + checked.stderr
    finally:
        cleanup(first, second)
