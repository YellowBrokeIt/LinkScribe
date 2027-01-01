"""An exited owned child must not be reported as a successful startup."""
import subprocess
import sys
from unittest.mock import patch

import pytest

import desktop_launcher as launcher


def _wait_to_exit(marker):
    # The child cannot exit before the second probe has actually begun.
    return [sys.executable, '-c',
            'import pathlib, sys, time; marker = pathlib.Path(sys.argv[1]); '
            'exec("while not marker.exists():\\n    time.sleep(.01)"); raise SystemExit(23)',
            str(marker)]


@pytest.mark.parametrize('foreground', [False, True])
def test_child_exit_during_health_probe(tmp_path, foreground):
    # Use an actual child and wait for its exit during the health call. The
    # health response could have come from a service that won the port race.
    marker = tmp_path / "release-child"
    children = []
    real_popen = subprocess.Popen

    def spawn(*args, **kwargs):
        child = real_popen(*args, **kwargs)
        children.append(child)
        return child

    def health(*args, **kwargs):
        if not children:
            return False
        marker.touch()
        assert children[0].wait(timeout=3) == 23
        return True

    with patch.object(launcher, 'probe', side_effect=health), \
         patch.object(launcher, '_server_command', return_value=_wait_to_exit(marker)), \
         patch.object(launcher.subprocess, 'Popen', side_effect=spawn):
        with pytest.raises(launcher.LauncherError, match='exited with code 23'):
            launcher.ensure_server(tmp_path, foreground=foreground, startup_timeout=3)
    assert len(children) == 1 and children[0].poll() == 23


def test_live_owned_child_still_returned(tmp_path):
    with patch.object(launcher, 'probe', side_effect=[False, True]), \
         patch.object(launcher, '_server_command', return_value=[sys.executable, '-c', 'import time; time.sleep(10)']):
        child = launcher.ensure_server(tmp_path, startup_timeout=3)
    try:
        assert child is not None and child.poll() is None
    finally:
        if child is not None:
            launcher._stop_owned_child(child)


def test_existing_service_does_not_spawn_child(tmp_path):
    with patch.object(launcher, 'probe', return_value=True), patch.object(launcher.subprocess, 'Popen') as spawn:
        assert launcher.ensure_server(tmp_path) is None
        spawn.assert_not_called()


def test_other_service_health_does_not_make_exited_child_ready(tmp_path):
    import json
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    marker = tmp_path / "release-child"
    children = []
    real_popen = subprocess.Popen
    real_probe = launcher.probe

    class Health(BaseHTTPRequestHandler):
        def do_GET(self):
            assert self.path == '/health'
            marker.touch()
            assert children[0].wait(timeout=3) == 23
            body = json.dumps({'status': 'ok', 'service': 'LinkScribe',
                               'installation_id': launcher.installation_id(tmp_path)}).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = HTTPServer((launcher.HOST, 0), Health, bind_and_activate=False)
    thread = None
    try:
        server.server_bind()
        port = server.server_port

        def spawn(*args, **kwargs):
            child = real_popen(*args, **kwargs)
            children.append(child)
            return child

        def probe(*args, **kwargs):
            nonlocal thread
            if not children:
                # Simulate the initial refusal; bound-but-not-listening sockets
                # do not behave identically on every operating system.
                return False
            if thread is None:
                server.server_activate()
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
            return real_probe(*args, **kwargs)

        with patch.object(launcher, 'probe', side_effect=probe), \
             patch.object(launcher, '_server_command', return_value=_wait_to_exit(marker)), \
             patch.object(launcher.subprocess, 'Popen', side_effect=spawn):
            with pytest.raises(launcher.LauncherError, match='exited with code 23'):
                launcher.ensure_server(tmp_path, port=port, startup_timeout=3)
        # The competing service is not owned by the launcher and still works.
        assert real_probe(tmp_path, port=port, timeout=3)
    finally:
        if thread is not None:
            server.shutdown()
            thread.join(timeout=3)
        server.server_close()
        for child in children:
            launcher._stop_owned_child(child)
