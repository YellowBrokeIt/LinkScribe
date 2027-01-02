"""Real Linux process controls for the link-provider runtime version probe."""
import os
from pathlib import Path
import signal
import sys
import time

import pytest

from runtime_check import _version_output

pytestmark = pytest.mark.skipif(sys.platform != 'linux' or not Path('/proc/self/stat').exists(),
                                reason='Linux process-state verification')


def executable(tmp_path, body):
    script = tmp_path / 'deno'
    script.write_text(f'#!{sys.executable}\n' + body, encoding='utf-8')
    script.chmod(0o700)
    return str(script)


def running(pid):
    try:
        state = Path(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()[0]
    except FileNotFoundError:
        return False
    return state not in {'Z', 'X'}


@pytest.mark.parametrize('action', [
    'raise SystemExit(0)',
    'time.sleep(60)',
    'sys.stdout.buffer.write(b"x" * (128 * 1024)); sys.stdout.flush(); time.sleep(60)',
])
def test_failed_version_probe_stops_child(tmp_path, action):
    pidfile = tmp_path / 'child.pid'
    script = executable(tmp_path, 'import subprocess, sys, time\n'
                        'child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])\n'
                        f'with open({str(pidfile)!r}, "w") as stream: stream.write(str(child.pid))\n'
                        + action + '\n')
    started = time.monotonic()
    try:
        assert _version_output('deno', script) is None
        assert time.monotonic() - started < 7
        pid = int(pidfile.read_text())
        deadline = time.monotonic() + 1
        while running(pid) and time.monotonic() < deadline:
            time.sleep(.02)
        assert not running(pid), 'failed version probe left a live child process'
    finally:
        if pidfile.exists():
            pid = int(pidfile.read_text())
            if running(pid):
                try:
                    os.kill(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass


@pytest.mark.parametrize('body, expected', [
    ('print("deno 2.3.0")\n', (2, 3, 0)),
    ('print("deno 2.3.0 (stable, release, x86_64-unknown-linux-gnu)")\n', (2, 3, 0)),
    ('print("deno 2.3.0-rc.1")\n', None),
    ('print("deno 2.3.0"); raise SystemExit(1)\n', None),
    ('import os; os.close(1); import time; time.sleep(60)\n', None),
])
def test_probe_output_and_exit_contract(tmp_path, body, expected):
    started = time.monotonic()
    assert _version_output('deno', executable(tmp_path, body)) == expected
    assert time.monotonic() - started < 7


@pytest.mark.parametrize('action, expected', [
    ('print("deno 2.3.0"); raise SystemExit(1)', None),
    ('print("not a version")', None),
    ('print("deno 2.3.0")', (2, 3, 0)),
    ('print("deno 2.3.0", flush=True); os.close(1); time.sleep(.15)', (2, 3, 0)),
])
def test_probe_cleans_child_without_inherited_stdout(tmp_path, action, expected):
    pidfile = tmp_path / 'child.pid'
    script = executable(tmp_path, 'import os, subprocess, sys, time\n'
                        'child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], '
                        'stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)\n'
                        f'with open({str(pidfile)!r}, "w") as stream: stream.write(str(child.pid))\n'
                        + action + '\n')
    try:
        assert _version_output('deno', script) == expected
        pid = int(pidfile.read_text())
        deadline = time.monotonic() + 1
        while running(pid) and time.monotonic() < deadline:
            time.sleep(.02)
        assert not running(pid), 'probe left a live child after stdout closed'
    finally:
        if pidfile.exists():
            pid = int(pidfile.read_text())
            if running(pid):
                try:
                    os.kill(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
