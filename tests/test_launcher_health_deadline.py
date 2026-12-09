"""The health timeout is a whole-response deadline, not an idle timeout."""
from contextlib import contextmanager
import json
import socket
import threading
import time

import pytest
import desktop_launcher as launcher


@contextmanager
def raw_server(parts, *, delay):
    with socket.socket() as listener:
        listener.bind((launcher.HOST, 0))
        listener.listen(1)
        listener.settimeout(3)
        stopped = threading.Event()

        def serve():
            try:
                connection, _ = listener.accept()
                with connection:
                    connection.settimeout(2)
                    request = b""
                    while not request.endswith(b"\r\n\r\n"):
                        chunk = connection.recv(4096)
                        if not chunk:
                            return
                        request += chunk
                    for part in parts:
                        if stopped.is_set():
                            break
                        connection.sendall(part)
                        if stopped.wait(delay):
                            break
            except OSError:
                pass  # Expected if the deadline closes the client mid-response.

        thread = threading.Thread(target=serve, daemon=True)
        thread.start()
        try:
            yield listener.getsockname()[1]
        finally:
            stopped.set()
            thread.join(4)
            assert not thread.is_alive()


def response(root, *, version="1.1"):
    body = json.dumps({"status": "ok", "service": "LinkScribe",
                       "installation_id": launcher.installation_id(root)}).encode()
    headers = (f"HTTP/{version} 200 OK\r\nContent-Type: application/json\r\n"
               f"Content-Length: {len(body)}\r\n\r\n").encode()
    return headers, body


@pytest.mark.parametrize("phase", ["headers", "body", "closing-body"])
def test_trickle_cannot_extend_health_deadline(tmp_path, phase):
    headers, body = response(tmp_path, version="1.0" if phase == "closing-body" else "1.1")
    if phase == "headers":
        # Every read receives bytes before the idle timeout, but the complete
        # valid status line/header cannot arrive before the total deadline.
        parts = [headers[:9], *[headers[i:i + 3] for i in range(9, len(headers), 3)], body]
    else:
        parts = [headers, *[body[i:i + 5] for i in range(0, len(body), 5)]]
    with raw_server(parts, delay=.04) as port:
        started = time.monotonic()
        with pytest.raises(launcher.LauncherError, match="health check is unavailable"):
            launcher.probe(tmp_path, port=port, timeout=.20)
        assert time.monotonic() - started < .75


@pytest.mark.parametrize("version", ["1.0", "1.1"])
def test_fast_fragmented_valid_health(tmp_path, version):
    headers, body = response(tmp_path, version=version)
    with raw_server([headers[:15], headers[15:], body[:9], body[9:]], delay=.01) as port:
        assert launcher.probe(tmp_path, port=port, timeout=1)


def test_refused_port_remains_distinct(tmp_path):
    with socket.socket() as reserved:
        reserved.bind((launcher.HOST, 0))
        assert launcher.probe(tmp_path, port=reserved.getsockname()[1], timeout=.2) is False


def test_slow_occupied_port_releases_lock_without_spawning(monkeypatch, tmp_path):
    headers, body = response(tmp_path)
    original = launcher.probe
    monkeypatch.setattr(launcher, "probe", lambda root, **kw: original(root, timeout=.2, **kw))
    monkeypatch.setattr(launcher.subprocess, "Popen", lambda *a, **k: pytest.fail("unexpected child"))
    with raw_server([headers, *[body[i:i + 5] for i in range(0, len(body), 5)]], delay=.04) as port:
        with pytest.raises(launcher.LauncherError):
            launcher.ensure_server(tmp_path, port=port)
    with launcher._startup_lock(tmp_path, timeout=.2):
        pass
