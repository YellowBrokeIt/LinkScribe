"""The offline installer and launchers must exclude concurrent startup."""
import json
import shutil
import subprocess
import sys
import zipfile

import pytest
from distribution import linux_bundle as bundle

pytestmark = pytest.mark.skipif(sys.platform != 'linux' or not shutil.which('ffmpeg'),
                                reason='Linux offline installer and real advisory locks')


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
    return root


def child_lock_status(root):
    # Use a separate interpreter and OS file descriptor, not a mocked lock.
    return subprocess.check_output([sys.executable, '-c', '''
import fcntl, sys
with open(sys.argv[1], 'a+b') as lock:
    try:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print('held')
    else:
        print('free')
''', str(root / '.startup.lock')], text=True).strip()


def test_occupied_startup_lock_refuses_before_creating_environment(candidate, monkeypatch):
    import fcntl
    lock_path = candidate / '.startup.lock'
    with lock_path.open('a+b') as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        # Do not let the parent regression actually install under another lock.
        def forbidden(*args, **kwargs):
            pytest.fail('installer attempted to start a subprocess while another launcher held the lock')
        monkeypatch.setattr(bundle.subprocess, 'run', forbidden)
        with pytest.raises(ValueError, match='startup holds the lock'):
            bundle.install(candidate)
        assert not (candidate / '.venv').exists()
    assert lock_path.is_file()


@pytest.mark.parametrize('bad_requirement', [False, True])
def test_install_excludes_startup_through_real_pip_and_cleanup(candidate, monkeypatch, bad_requirement):
    if bad_requirement:
        requirements = candidate / 'requirements.txt'
        requirements.write_text('nonexistent-offline-fixture==1.0\n', encoding='utf-8')
        manifest_path = candidate / bundle.MANIFEST
        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
        manifest['files']['requirements.txt'] = bundle.digest(requirements)
        manifest_path.write_text(json.dumps(manifest), encoding='utf-8')
    original_run = subprocess.run
    observed = []

    def run_with_probe(*args, **kwargs):
        # check_output calls subprocess.run too: use the original function
        # during the independent lock probe to avoid recursively observing it.
        with monkeypatch.context() as patch:
            patch.setattr(bundle.subprocess, 'run', original_run)
            observed.append(child_lock_status(candidate))
        return original_run(*args, **kwargs)

    # An actual venv and actual local-only pip invocations, with the lock
    # checked by an independent process at each command boundary.
    with monkeypatch.context() as patch:
        patch.setattr(bundle.subprocess, 'run', run_with_probe)
        if bad_requirement:
            with pytest.raises(subprocess.CalledProcessError):
                bundle.install(candidate)
        else:
            python = bundle.install(candidate)
    assert observed == ['held'] * (3 if bad_requirement else 4)
    assert child_lock_status(candidate) == 'free'
    assert (candidate / '.startup.lock').is_file()
    if bad_requirement:
        assert not (candidate / '.venv').exists()
    else:
        assert subprocess.check_output([str(python), '-c', 'import bundle_probe; print(bundle_probe.VALUE)']).strip() == b'42'
