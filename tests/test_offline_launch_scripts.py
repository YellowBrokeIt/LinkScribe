"""Exercise the Linux entry points without starting an unrelated service or pip."""
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(sys.platform != 'linux' or not shutil.which('bash'), reason='Linux launcher scripts')


@pytest.fixture
def installation(tmp_path):
    root = tmp_path / 'installation with spaces'
    root.mkdir()
    for name in ('start_linux.sh', 'launch.sh'):
        shutil.copyfile(ROOT / name, root / name)
    log = tmp_path / 'commands'
    shim = tmp_path / 'bin'
    shim.mkdir()
    python3 = shim / 'python3'
    python3.write_text('#!/bin/sh\nprintf "system:%s\\n" "$*" >> "$COMMAND_LOG"\nexit 91\n')
    python3.chmod(0o755)
    env = dict(os.environ, PATH=str(shim) + os.pathsep + os.environ['PATH'], COMMAND_LOG=str(log))
    return root, log, env


def installed(root):
    python = root / '.venv/bin/python'
    python.parent.mkdir(parents=True)
    python.write_text('#!/bin/sh\nif [ "$1" = -c ]; then exit 3; fi\nprintf "venv:%s\\n" "$*" >> "$COMMAND_LOG"\n')
    python.chmod(0o755)


def run_script(installation, name):
    root, _, env = installation
    return subprocess.run(['bash', str(root / name)], cwd=root.parent, env=env, capture_output=True, text=True, timeout=10)


@pytest.mark.parametrize('name,expected', [('start_linux.sh', 'venv:desktop_launcher.py --foreground-no-browser'), ('launch.sh', 'venv:desktop_launcher.py')])
def test_installed_bundle_never_invokes_pip(installation, name, expected):
    root, log, _ = installation
    (root / 'bundle-manifest.json').write_text('{}')
    installed(root)
    assert run_script(installation, name).returncode == 0
    assert log.read_text().splitlines() == [expected]


@pytest.mark.parametrize('name', ['start_linux.sh', 'launch.sh'])
@pytest.mark.parametrize('broken_manifest', [False, True])
def test_uninstalled_bundle_never_creates_online_environment(installation, name, broken_manifest):
    root, log, _ = installation
    manifest = root / 'bundle-manifest.json'
    if broken_manifest:
        manifest.symlink_to('missing-manifest')
    else:
        manifest.write_text('{}')
    result = run_script(installation, name)
    assert result.returncode == 1
    assert 'distribution/linux_bundle.py install' in result.stderr
    assert not log.exists()
    assert not (root / '.venv').exists()


def test_source_checkout_start_preserves_existing_install_behavior(installation):
    root, log, _ = installation
    installed(root)
    assert run_script(installation, 'start_linux.sh').returncode == 0
    assert log.read_text().splitlines() == ['venv:-m pip install -r requirements.txt', 'venv:desktop_launcher.py --foreground-no-browser']


def test_source_checkout_missing_environment_keeps_original_guidance(installation):
    result = run_script(installation, 'launch.sh')
    assert result.returncode == 1
    assert 'bash start_linux.sh first' in result.stderr
