"""Loopback health identity and owned-child lifecycle, without media/model downloads."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import socket
import subprocess
import threading

import pytest
from fastapi.testclient import TestClient

import app
import desktop_launcher as launcher


@contextmanager
def health_server(body, *, status=200, content_type="application/json", location=None):
    seen = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append(self.path)
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            if location:
                self.send_header("Location", location)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_):
            pass

    with ThreadingHTTPServer((launcher.HOST, 0), Handler) as server:
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": .02})
        thread.start()
        try:
            yield server.server_port, seen
        finally:
            server.shutdown()
            thread.join(timeout=3)


def health(root):
    return {"status": "ok", "service": "LinkScribe", "installation_id": launcher.installation_id(root)}


def test_actual_health_identifies_this_installation(monkeypatch, tmp_path):
    monkeypatch.setattr(app, "ROOT", tmp_path)
    monkeypatch.setattr(app, "runtime_details", lambda: {"supported": False})
    response = TestClient(app.app).get("/health")
    assert response.status_code == 200
    assert response.json() == {**health(tmp_path), "js_runtime": {"supported": False}}
    assert launcher.installation_id(tmp_path) != launcher.installation_id(tmp_path / "other")
    assert launcher.installation_id(tmp_path / ".." / tmp_path.name) == launcher.installation_id(tmp_path)


def test_existing_exact_installation_reused_without_spawning(monkeypatch, tmp_path):
    def no_spawn(*args, **kwargs):
        pytest.fail("Reuse must not start another child")
    monkeypatch.setattr(launcher.subprocess, "Popen", no_spawn)
    with health_server(json.dumps(health(tmp_path)).encode()) as (port, seen):
        assert launcher.ensure_server(tmp_path, port=port) is None
        assert seen == ["/health"]
    assert not (tmp_path / "server.log").exists()


@pytest.mark.parametrize("kind", ["other_app", "other_install", "legacy", "html", "wrong_status",
                                  "malformed_json", "oversized", "not_object", "redirect"])
def test_occupied_unverified_port_rejected_without_spawn(monkeypatch, tmp_path, kind):
    value = health(tmp_path)
    status, content_type, location = 200, "application/json", None
    if kind == "other_app":
        value["service"] = "OtherApp"
    elif kind == "other_install":
        value = health(tmp_path / "another")
    elif kind == "legacy":
        del value["installation_id"]
    elif kind == "wrong_status":
        value["status"] = "starting"
    elif kind == "html":
        content_type = "text/html"
    elif kind == "not_object":
        value = [value]
    elif kind == "redirect":
        status, location = 302, "/wrong"
    body = json.dumps(value).encode()
    if kind == "malformed_json":
        body = b'{"status":'
    elif kind == "oversized":
        body = b" " * (launcher.MAX_HEALTH_BYTES + 1)
    def no_spawn(*args, **kwargs):
        pytest.fail("Unverified occupied port must not start a child")
    monkeypatch.setattr(launcher.subprocess, "Popen", no_spawn)
    with health_server(body, status=status, content_type=content_type, location=location) as (port, seen):
        with pytest.raises(launcher.LauncherError, match="not this LinkScribe installation"):
            launcher.ensure_server(tmp_path, port=port)
        assert seen == ["/health"]  # in particular, no redirect followed
    assert not (tmp_path / "server.log").exists()


def available_port():
    with socket.socket() as sock:
        sock.bind((launcher.HOST, 0))
        return sock.getsockname()[1]


def test_refused_connection_starts_real_uvicorn_and_reuses_it(tmp_path):
    # A minimal owned ASGI fixture, not a mock of the network or child process.
    body = json.dumps(health(tmp_path)).encode()
    (tmp_path / "app.py").write_text(
        'async def app(scope, receive, send):\n'
        '    if scope["type"] != "http":\n        return\n'
        f'    body = {body!r}\n'
        '    await send({"type":"http.response.start","status":200,"headers":'
        '[(b"content-type",b"application/json"),(b"content-length",str(len(body)).encode())]})\n'
        '    await send({"type":"http.response.body","body":body})\n', encoding="utf-8")
    port = available_port()
    assert launcher.probe(tmp_path, port=port) is False
    child = launcher.ensure_server(tmp_path, port=port, startup_timeout=15)
    assert child is not None
    try:
        assert child.poll() is None
        assert launcher.probe(tmp_path, port=port)
        assert launcher.ensure_server(tmp_path, port=port) is None
        assert child.poll() is None
    finally:
        launcher._stop_owned_child(child)
    assert child.poll() is not None


def test_failed_child_is_not_treated_as_healthy(tmp_path):
    (tmp_path / "app.py").write_text('raise RuntimeError("fixture startup failure")\n', encoding="utf-8")
    port = available_port()
    with pytest.raises(launcher.LauncherError, match="exited with code"):
        launcher.ensure_server(tmp_path, port=port, startup_timeout=15)
    assert "fixture startup failure" in (tmp_path / "server.log").read_text(encoding="utf-8")
    assert launcher.probe(tmp_path, port=port) is False


def test_browser_is_never_opened_when_startup_fails(monkeypatch):
    def reject(root):
        raise launcher.LauncherError("wrong service")
    monkeypatch.setattr(launcher, "ensure_server", reject)
    monkeypatch.setattr(launcher, "open_browser", lambda _: pytest.fail("Browser opened after failure"))
    assert launcher.main() == 1


def test_unverified_port_after_spawn_cleans_only_owned_child(monkeypatch, tmp_path):
    class Child:
        stopped = False
        def poll(self):
            return 0 if self.stopped else None
        def terminate(self):
            self.stopped = True
        def wait(self, timeout):
            assert self.stopped
            return 0
    child = Child()
    monkeypatch.setattr(launcher.subprocess, "Popen", lambda *a, **k: child)
    calls = []
    def probe(*args, **kwargs):
        calls.append(True)
        if len(calls) == 1:
            return False
        raise launcher.LauncherError("another service acquired port")
    monkeypatch.setattr(launcher, "probe", probe)
    with pytest.raises(launcher.LauncherError, match="another service acquired port"):
        launcher.ensure_server(tmp_path)
    assert child.stopped and len(calls) == 2
