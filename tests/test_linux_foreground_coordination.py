"""Run actual Linux shell entry points and owned ASGI children on loopback."""
import json
import os
from pathlib import Path
import shutil
import shlex
import signal
import socket
import subprocess
import sys
import time

import pytest
import desktop_launcher as launcher

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(sys.platform != 'linux' or not shutil.which('bash'), reason='Linux process lifecycle')


def wait_for(predicate, timeout=12):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(.05)
    pytest.fail('fixture did not reach expected state')


@pytest.fixture
def installation(tmp_path):
    # The public shell entry points use a fixed port. Never disturb another app.
    with socket.socket() as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((launcher.HOST, launcher.PORT))
        except OSError:
            pytest.skip('LinkScribe port already occupied')
    root = tmp_path / 'installed bundle with spaces'
    root.mkdir()
    for name in ('desktop_launcher.py', 'start_linux.sh', 'launch.sh'):
        shutil.copyfile(ROOT / name, root / name)
    (root / 'bundle-manifest.json').write_text('{}')
    python = root / '.venv/bin/python'
    python.parent.mkdir(parents=True)
    # A wrapper retains the test interpreter's actual venv/site-packages;
    # a symlink outside that venv can silently select the base interpreter.
    python.write_text('#!/bin/sh\nexec ' + shlex.quote(sys.executable) + ' "$@"\n')
    python.chmod(0o755)
    body = json.dumps({'status': 'ok', 'service': 'LinkScribe',
                       'installation_id': launcher.installation_id(root)}).encode()
    # An ASGI lifespan marker reveals duplicate app startup even if the second
    # child later fails to bind. No model or provider fixture calls are needed.
    (root / 'app.py').write_text(f'''
import asyncio, os
from pathlib import Path
async def app(scope, receive, send):
    if scope['type'] == 'lifespan':
        while True:
            message = await receive()
            if message['type'] == 'lifespan.startup':
                with Path('startup-pids').open('a') as log:
                    log.write(str(os.getpid()) + '\\n')
                if Path('hold-startup').exists():
                    await asyncio.sleep(60)
                await send({{'type':'lifespan.startup.complete'}})
            elif message['type'] == 'lifespan.shutdown':
                Path('shutdown-pid').write_text(str(os.getpid()))
                await send({{'type':'lifespan.shutdown.complete'}})
                return
    elif scope['type'] == 'http':
        body = {body!r}
        await send({{'type':'http.response.start','status':200,'headers':
            [(b'content-type',b'application/json'),(b'content-length',str(len(body)).encode())]}})
        await send({{'type':'http.response.body','body':body}})
''')
    # Browser command is an owned fixture, never a real desktop action.
    shim = tmp_path / 'shim'
    shim.mkdir()
    browser = shim / 'google-chrome'
    browser.write_text('#!/bin/sh\nprintf "%s\\n" "$1" >> "$BROWSER_MARKER"\n')
    browser.chmod(0o755)
    env = dict(os.environ, PATH=str(shim) + os.pathsep + os.environ['PATH'],
               BROWSER_MARKER=str(root / 'browser-url'), PIP_INDEX_URL='http://127.0.0.1:1/offline')
    return root, env


def spawn(root, env, name='start_linux.sh'):
    return subprocess.Popen(['bash', str(root / name)], cwd=root.parent, env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            start_new_session=True)


def cleanup(process):
    if process.poll() is None:
        process.terminate()
    try:
        process.communicate(timeout=8)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.communicate(timeout=5)


def healthy(root):
    return launcher.probe(root, timeout=.5)


def test_two_linux_entrypoints_share_one_startup(installation):
    root, env = installation
    first = spawn(root, env)
    second = None
    try:
        wait_for(lambda: healthy(root))
        second = spawn(root, env)
        output, _ = second.communicate(timeout=12)
        assert second.returncode == 0, output
        assert len((root / 'startup-pids').read_text().splitlines()) == 1
        assert first.poll() is None and healthy(root)
        assert not (root / 'browser-url').exists()
        desktop = subprocess.run(['bash', str(root / 'launch.sh')], cwd=root.parent,
                                 env=env, capture_output=True, text=True, timeout=12)
        assert desktop.returncode == 0, desktop.stderr
        wait_for(lambda: (root / 'browser-url').exists())
        assert (root / 'browser-url').read_text().strip() == 'http://127.0.0.1:8765'
        assert len((root / 'startup-pids').read_text().splitlines()) == 1
    finally:
        if second is not None:
            cleanup(second)
        cleanup(first)
    assert not healthy(root)
    assert (root / 'shutdown-pid').read_text() == (root / 'startup-pids').read_text().strip()


def test_foreground_refuses_foreign_service_before_app_startup(installation):
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    import threading
    root, env = installation
    class Foreign(BaseHTTPRequestHandler):
        def do_GET(self):
            body = b'{"status":"ok","service":"OtherApp"}'
            self.send_response(200)
            self.send_header('Content-Type','application/json')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        def log_message(self, *_):
            pass
    with ThreadingHTTPServer((launcher.HOST, launcher.PORT), Foreign) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        child = spawn(root, env)
        try:
            output, _ = child.communicate(timeout=12)
            assert child.returncode != 0
            assert 'not this LinkScribe installation' in output
            assert not (root / 'startup-pids').exists()
            with pytest.raises(launcher.LauncherError):
                healthy(root)
        finally:
            cleanup(child)
            server.shutdown()
            thread.join(3)


def test_parent_only_termination_stops_owned_ready_child(installation):
    root, env = installation
    process = spawn(root, env)
    try:
        wait_for(lambda: healthy(root))
        pid = (root / 'startup-pids').read_text().strip()
        process.send_signal(signal.SIGTERM)
        output, _ = process.communicate(timeout=12)
        assert process.returncode in (143, -signal.SIGTERM), output
        assert not healthy(root)
        assert (root / 'shutdown-pid').read_text() == pid
        # A fresh foreground run can use the same lock and port.
        with launcher._startup_lock(root, timeout=.5):
            pass
    finally:
        cleanup(process)


def test_cancellation_during_startup_releases_child_and_lock(installation):
    root, env = installation
    (root / 'hold-startup').touch()
    process = spawn(root, env)
    pid = None
    try:
        wait_for(lambda: (root / 'startup-pids').exists())
        pid = int((root / 'startup-pids').read_text().strip())
        process.send_signal(signal.SIGTERM)
        output, _ = process.communicate(timeout=14)
        assert process.returncode == 143, output
        with pytest.raises(ProcessLookupError):
            os.kill(pid, 0)
        with launcher._startup_lock(root, timeout=.5):
            pass
        assert not healthy(root)
    finally:
        cleanup(process)


def test_cancelled_lock_wait_does_not_start_app(installation):
    root, env = installation
    with launcher._startup_lock(root, timeout=1):
        process = spawn(root, env)
        try:
            # Wait for the actual launcher to open the contested lock. A fixed
            # sleep can signal the shell or interpreter before handlers exist.
            def waiting_for_lock():
                if process.poll() is not None:
                    pytest.fail('launcher exited instead of waiting for the lock')
                for fd in Path(f'/proc/{process.pid}/fd').iterdir():
                    try:
                        if fd.readlink() == root / '.startup.lock':
                            return True
                    except FileNotFoundError:
                        pass
                return False
            wait_for(waiting_for_lock)
            process.send_signal(signal.SIGTERM)
            output, _ = process.communicate(timeout=3)
            assert process.returncode == 143, output
            assert not (root / 'startup-pids').exists()
        finally:
            cleanup(process)
    with launcher._startup_lock(root, timeout=.5):
        pass


def test_two_simultaneous_foreground_shells_start_once(installation):
    root, env = installation
    first, second = spawn(root, env), spawn(root, env)
    try:
        wait_for(lambda: healthy(root))
        wait_for(lambda: first.poll() is not None or second.poll() is not None)
        completed, owner = (first, second) if first.poll() is not None else (second, first)
        output, _ = completed.communicate(timeout=3)
        assert completed.returncode == 0, output
        assert owner.poll() is None
        assert len((root / 'startup-pids').read_text().splitlines()) == 1
    finally:
        cleanup(first)
        cleanup(second)
    assert not healthy(root)
