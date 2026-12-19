"""Windows entry-point identity and foreground lifecycle; no media dependencies."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import socket
import subprocess
import sys
import threading

import pytest
import desktop_launcher as launcher


ROOT = Path(__file__).resolve().parents[1]
URL = "http://127.0.0.1:8765"


def test_windows_entry_delegates_before_opening_browser():
    script = (ROOT / "start_windows.bat").read_text()
    assert 'start ""' not in script.lower()
    assert "-m uvicorn" not in script
    assert r".venv\Scripts\python.exe desktop_launcher.py" in script
    assert 'set "launcher_status=%errorlevel%"' in script
    assert "exit /b %launcher_status%" in script


@pytest.mark.parametrize("fails", [False, True])
def test_windows_default_browser(monkeypatch, capsys, fails):
    seen = []
    def startfile(url):
        seen.append(url)
        if fails:
            raise OSError("no association")
    monkeypatch.setattr(launcher.sys, "platform", "win32")
    monkeypatch.setattr(launcher.os, "startfile", startfile, raising=False)
    monkeypatch.setattr(launcher.shutil, "which", lambda _: pytest.fail("Linux browser lookup"))
    launcher.open_browser(URL)
    assert seen == [URL]
    assert (("Open " + URL + " manually") in capsys.readouterr().err) == fails


@contextmanager
def health_server(root, valid):
    body = json.dumps({"status": "ok", "service": "LinkScribe" if valid else "OtherApp",
                       "installation_id": launcher.installation_id(root)}).encode()
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        def log_message(self, *_):
            pass
    with ThreadingHTTPServer((launcher.HOST, 0), Handler) as server:
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": .02})
        thread.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            thread.join(timeout=3)


@pytest.mark.parametrize("valid", [False, True])
def test_foreground_existing_port(monkeypatch, tmp_path, valid):
    with health_server(tmp_path, valid) as port:
        original = launcher.ensure_server
        monkeypatch.setattr(launcher, "ensure_server", lambda _: original(tmp_path, port=port))
        monkeypatch.setattr(launcher, "PORT", port)
        monkeypatch.setattr(launcher.subprocess, "Popen", lambda *a, **k: pytest.fail("unexpected spawn"))
        monkeypatch.setattr(launcher, "_stop_owned_child", lambda _: pytest.fail("unowned stop"))
        opened = []
        monkeypatch.setattr(launcher, "open_browser", opened.append)
        assert launcher.main(foreground=True) == (0 if valid else 1)
        assert opened == ([f"http://127.0.0.1:{port}"] if valid else [])
        if valid:
            assert launcher.probe(tmp_path, port=port)
        else:
            with pytest.raises(launcher.LauncherError):
                launcher.probe(tmp_path, port=port)


def test_foreground_real_child_health_before_browser_and_wait(monkeypatch, tmp_path):
    body = json.dumps({"status": "ok", "service": "LinkScribe",
                       "installation_id": launcher.installation_id(tmp_path)}).encode()
    (tmp_path / "app.py").write_text(
        'async def app(scope, receive, send):\n'
        '    if scope["type"] != "http":\n        return\n'
        f'    body = {body!r}\n'
        '    await send({"type":"http.response.start","status":200,"headers":'
        '[(b"content-type",b"application/json"),(b"content-length",str(len(body)).encode())]})\n'
        '    await send({"type":"http.response.body","body":body})\n', encoding="utf-8")
    with socket.socket() as sock:
        sock.bind((launcher.HOST, 0))
        port = sock.getsockname()[1]
    original = launcher.ensure_server
    children = []
    def ensure(_):
        child = original(tmp_path, port=port, startup_timeout=15)
        children.append(child)
        return child
    def open_browser(url):
        assert url == f"http://127.0.0.1:{port}"
        assert launcher.probe(tmp_path, port=port)
        assert children[0].poll() is None
        children[0].terminate()
    monkeypatch.setattr(launcher, "ensure_server", ensure)
    monkeypatch.setattr(launcher, "open_browser", open_browser)
    monkeypatch.setattr(launcher, "PORT", port)
    try:
        result = launcher.main(foreground=True)
        assert children[0].poll() is not None
        assert result == children[0].returncode
        assert launcher.probe(tmp_path, port=port) is False
    finally:
        for child in children:
            if child is not None:
                launcher._stop_owned_child(child)


@pytest.mark.parametrize("interrupted_at", ["browser", "wait"])
@pytest.mark.parametrize("graceful", [True, False])
def test_foreground_interrupt_only_stops_owned_child(monkeypatch, interrupted_at, graceful):
    calls = []
    class Child:
        def wait(self, timeout=None):
            calls.append(timeout)
            if timeout is None:
                raise KeyboardInterrupt
            if not graceful:
                raise subprocess.TimeoutExpired("uvicorn", timeout)
            return 0
    child = Child()
    def browser(_):
        if interrupted_at == "browser":
            raise KeyboardInterrupt
    monkeypatch.setattr(launcher, "ensure_server", lambda _: child)
    monkeypatch.setattr(launcher, "open_browser", browser)
    stopped = []
    monkeypatch.setattr(launcher, "_stop_owned_child", stopped.append)
    assert launcher.main(foreground=True) == 130
    assert calls == ([None, 5] if interrupted_at == "wait" else [5])
    assert stopped == ([] if graceful else [child])


def test_default_nonforeground_does_not_wait(monkeypatch):
    class Child:
        def wait(self):
            pytest.fail("Linux desktop launcher must remain detached")
    monkeypatch.setattr(launcher, "ensure_server", lambda _: Child())
    monkeypatch.setattr(launcher, "open_browser", lambda _: None)
    assert launcher.main() == 0
