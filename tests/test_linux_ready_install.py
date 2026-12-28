"""Source preparation must never change dependencies under a ready server."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import threading

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(sys.platform != 'linux' or not shutil.which('flock'),
                                reason='Linux source launcher and flock')


@pytest.mark.parametrize('installed', [True, False])
@pytest.mark.parametrize('health', ['ready', 'foreign', 'refused'])
def test_source_preflight(tmp_path, installed, health):
    root = tmp_path / 'installation with spaces'
    root.mkdir()
    shutil.copyfile(ROOT / 'start_linux.sh', root / 'start_linux.sh')
    shutil.copyfile(ROOT / 'desktop_launcher.py', root / 'real_launcher.py')
    # Use the actual production health parser on a private, ephemeral port.
    # Only the later dependency/install and server commands are shims.
    (root / 'desktop_launcher.py').write_text(
        'import os\nfrom real_launcher import LauncherError, probe as real_probe\n'
        'def probe(root):\n    return real_probe(root, port=int(os.environ["TEST_PORT"]))\n')
    import hashlib
    identity = hashlib.sha256(os.fsencode(str(root.resolve()))).hexdigest()
    events = tmp_path / 'events'
    shim = tmp_path / 'python3'
    shim.write_text('''#!/bin/sh
case "$1" in
-c) exec "$REAL_PYTHON" "$@" ;;
-m)
  if [ "$2" = venv ]; then
    echo venv >> "$EVENTS"
    mkdir -p .venv/bin
    cp "$0" .venv/bin/python
  elif [ "$2" = pip ]; then
    echo pip >> "$EVENTS"
  else exit 91; fi
  ;;
desktop_launcher.py)
  if [ -e /proc/$$/fd/9 ]; then exit 93; fi
  echo launch >> "$EVENTS"
  ;;
*) exit 92 ;;
esac
''')
    shim.chmod(0o755)
    if installed:
        venv = root / '.venv/bin/python'
        venv.parent.mkdir(parents=True)
        shutil.copyfile(shim, venv)
        venv.chmod(0o755)

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            body = json.dumps({'status': 'ok', 'service': 'LinkScribe',
                               'installation_id': identity if health == 'ready' else 'foreign'}).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = None
    thread = None
    # Keep a bound, non-listening socket for refused cases so a different
    # process cannot acquire the ephemeral port during the probe.
    reserved = None
    try:
        if health == 'refused':
            reserved = socket.socket()
            reserved.bind(('127.0.0.1', 0))
            port = reserved.getsockname()[1]
        else:
            server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
            port = server.server_port
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
        env = dict(os.environ, PATH=str(tmp_path) + os.pathsep + os.environ['PATH'],
                   REAL_PYTHON=sys.executable, EVENTS=str(events), TEST_PORT=str(port))
        result = subprocess.run(['bash', str(root / 'start_linux.sh')], cwd=tmp_path,
                                env=env, capture_output=True, text=True, timeout=15)
        seen = events.read_text().splitlines() if events.exists() else []
        if health == 'ready':
            assert result.returncode == 0, result.stderr
            assert 'Reusing the existing server' in result.stdout
            assert seen == []
        elif health == 'foreign':
            assert result.returncode == 1, result.stdout + result.stderr
            assert 'not this LinkScribe installation' in result.stderr
            assert seen == []
        else:
            assert result.returncode == 0, result.stderr
            assert seen == (['pip', 'launch'] if installed else ['venv', 'pip', 'launch'])
        # Failure/reuse and the successful preparation path release the lock.
        import fcntl
        with (root / '.startup.lock').open('a+b') as handle:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    finally:
        if reserved is not None:
            reserved.close()
        if server is not None:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)
