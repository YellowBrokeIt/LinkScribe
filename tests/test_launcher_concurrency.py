"""Exercise the startup lock with independent launcher processes."""
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import time

import pytest

import desktop_launcher as launcher


# A deliberately delayed first refused probe makes the original race reproducible:
# both launchers can see the empty port before either starts uvicorn.
WORKER = r'''
import os, sys, time
from pathlib import Path
import desktop_launcher as launcher
root = Path(sys.argv[1])
port = int(sys.argv[2])
label = sys.argv[3]
original_probe = launcher.probe
original_spawn = launcher.subprocess.Popen
first = True

def probe(*args, **kwargs):
    global first
    result = original_probe(*args, **kwargs)
    if first:
        first = False
        if not result:
            time.sleep(0.75)
    return result

def spawn(*args, **kwargs):
    child = original_spawn(*args, **kwargs)
    (root / (label + '.pid')).write_text(str(child.pid))
    return child

launcher.probe = probe
launcher.subprocess.Popen = spawn
(root / (label + '.ready')).touch()
while not (root / 'go').exists():
    time.sleep(0.01)
child = launcher.ensure_server(root, port=port, startup_timeout=12)
print('started' if child is not None else 'reused', flush=True)
'''


def _wait_for(predicate, seconds=5):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.02)
    pytest.fail('fixture did not become ready')


@pytest.mark.skipif(os.name != 'posix', reason='POSIX child cleanup in this fixture')
def test_two_independent_launchers_start_exactly_one_child(tmp_path):
    with socket.socket() as sock:
        sock.bind((launcher.HOST, 0))
        port = sock.getsockname()[1]
    body = json.dumps({'status': 'ok', 'service': 'LinkScribe',
                       'installation_id': launcher.installation_id(tmp_path)}).encode()
    (tmp_path / 'app.py').write_text(
        'async def app(scope, receive, send):\n'
        '    if scope["type"] != "http":\n        return\n'
        f'    body = {body!r}\n'
        '    await send({"type":"http.response.start","status":200,"headers":'
        '[(b"content-type",b"application/json"),(b"content-length",str(len(body)).encode())]})\n'
        '    await send({"type":"http.response.body","body":body})\n', encoding='utf-8')
    env = dict(os.environ, PYTHONPATH=str(Path(launcher.__file__).resolve().parent))
    workers = []
    try:
        for label in ('one', 'two'):
            workers.append(subprocess.Popen(
                [sys.executable, '-c', WORKER, str(tmp_path), str(port), label],
                env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True))
        _wait_for(lambda: all((tmp_path / (label + '.ready')).exists() for label in ('one', 'two')))
        (tmp_path / 'go').touch()
        results = [worker.communicate(timeout=20) for worker in workers]
        assert len(list(tmp_path.glob('*.pid'))) == 1, results
        assert all(worker.returncode == 0 for worker in workers), results
        assert sorted(out.strip() for out, _ in results) == ['reused', 'started']
        assert launcher.probe(tmp_path, port=port)
    finally:
        for worker in workers:
            if worker.poll() is None:
                worker.kill()
                worker.communicate(timeout=5)
        for pidfile in tmp_path.glob('*.pid'):
            try:
                os.killpg(int(pidfile.read_text()), signal.SIGTERM)
            except ProcessLookupError:
                pass


def test_lock_contention_has_bounded_wait(tmp_path):
    with launcher._startup_lock(tmp_path, timeout=1):
        start = time.monotonic()
        with pytest.raises(launcher.LauncherError, match='Another LinkScribe launcher'):
            with launcher._startup_lock(tmp_path, timeout=0.15):
                pytest.fail('entered a held lock')
        assert time.monotonic() - start < 2
    with launcher._startup_lock(tmp_path, timeout=1):
        pass


def test_lock_released_after_exception(tmp_path):
    with pytest.raises(RuntimeError, match='startup failed'):
        with launcher._startup_lock(tmp_path, timeout=1):
            raise RuntimeError('startup failed')
    with launcher._startup_lock(tmp_path, timeout=1):
        pass


def test_lock_released_after_process_exit(tmp_path):
    env = dict(os.environ, PYTHONPATH=str(Path(launcher.__file__).resolve().parent))
    worker = subprocess.Popen([sys.executable, '-c',
        'import desktop_launcher as l, sys, time; from pathlib import Path\n'
        'with l._startup_lock(Path(sys.argv[1]), timeout=1):\n'
        ' print("held", flush=True)\n'
        ' time.sleep(60)\n', str(tmp_path)], env=env,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        assert worker.stdout.readline().strip() == 'held'
    finally:
        worker.kill()
        worker.communicate(timeout=5)
    with launcher._startup_lock(tmp_path, timeout=1):
        pass
