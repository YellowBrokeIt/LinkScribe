"""Linux foreground children must not outlive a hard-killed launcher."""
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import time

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(sys.platform != 'linux', reason='Linux process lifecycle')


def wait_for(predicate, seconds=8):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(.05)
    return False


def listening(port):
    try:
        with socket.create_connection(('127.0.0.1', port), timeout=.2):
            return True
    except OSError:
        return False


def alive(pid):
    try:
        # An orphan may be a zombie until the environment's init reaps it.
        return Path(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()[0] != 'Z'
    except FileNotFoundError:
        return False


@pytest.mark.parametrize('phase', ['ready', 'starting', 'detached'])
def test_launcher_parent_death(tmp_path, phase):
    pytest.importorskip('uvicorn')
    shutil.copyfile(ROOT / 'desktop_launcher.py', tmp_path / 'desktop_launcher.py')
    (tmp_path / 'app.py').write_text('''import asyncio, json, os
from pathlib import Path
from desktop_launcher import installation_id
async def app(scope, receive, send):
    if scope['type'] == 'lifespan':
        await receive()
        Path('child.pid').write_text(str(os.getpid()))
        if os.environ.get('SLOW_START') == '1':
            await asyncio.sleep(2)
        await send({'type': 'lifespan.startup.complete'})
        await receive()
        Path('shutdown').touch()
        await send({'type': 'lifespan.shutdown.complete'})
        return
    body = json.dumps({'status':'ok','service':'LinkScribe','installation_id':installation_id(Path.cwd())}).encode()
    await send({'type':'http.response.start','status':200,'headers':[(b'content-type',b'application/json'),(b'content-length',str(len(body)).encode())]})
    await send({'type':'http.response.body','body':body})
''')
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    command = ('from desktop_launcher import linux_foreground; from pathlib import Path; '
               f'raise SystemExit(linux_foreground(Path.cwd(), port={port}))')
    if phase == 'detached':
        command = ('from desktop_launcher import ensure_server; from pathlib import Path; import time; '
                   f'ensure_server(Path.cwd(), port={port}); time.sleep(60)')
    env = dict(os.environ, SLOW_START='1' if phase == 'starting' else '0')
    parent = subprocess.Popen([sys.executable, '-c', command], cwd=tmp_path, env=env,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              start_new_session=True)
    pid = None
    try:
        marker = tmp_path / 'child.pid'
        assert wait_for(lambda: marker.exists() and marker.stat().st_size > 0)
        pid = int(marker.read_text())
        if phase != 'starting':
            assert wait_for(lambda: listening(port))
            # Allow the launcher's readiness loop to finish.
            time.sleep(.5)
        else:
            assert not listening(port)
        assert alive(pid)
        parent.kill()  # Kill the launcher only, never its process group.
        parent.wait(timeout=5)
        if phase == 'detached':
            assert alive(pid) and listening(port)
        else:
            assert wait_for(lambda: not alive(pid)), 'orphaned foreground server'
            assert not listening(port)
            if phase == 'ready':
                assert (tmp_path / 'shutdown').exists(), 'ready server did not shut down gracefully'
            import fcntl
            with (tmp_path / '.startup.lock').open('a+b') as handle:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    finally:
        if parent.poll() is None:
            parent.kill()
            parent.wait(timeout=5)
        if pid is not None and alive(pid):
            os.kill(pid, signal.SIGTERM)
            if not wait_for(lambda: not alive(pid), 5):
                os.kill(pid, signal.SIGKILL)


def test_bootstrap_refuses_already_missing_parent(tmp_path):
    from desktop_launcher import _LINUX_FOREGROUND_BOOTSTRAP
    marker = tmp_path / 'should-not-run'
    result = subprocess.run([sys.executable, '-c', _LINUX_FOREGROUND_BOOTSTRAP,
                             '0', '-c', f'open({str(marker)!r}, "w").close()'],
                            timeout=5, capture_output=True)
    assert result.returncode == 128 + signal.SIGTERM
    assert not marker.exists()
