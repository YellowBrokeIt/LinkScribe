"""Exercise the actual hosted download/checksum shell against a local reset."""
import hashlib
import os
from pathlib import Path
import shutil
import socket
import socketserver
import struct
import subprocess
import sys
import threading

import pytest
import yaml


pytestmark = pytest.mark.skipif(
    sys.platform != "linux" or not shutil.which("curl") or not shutil.which("sha256sum"),
    reason="The hosted runtime download executes on Linux with curl and sha256sum",
)
WORKFLOW = Path(__file__).parents[1] / ".github/workflows/independent-qa.yml"
PIN = "f8adcb7e08d272283a4bd3abc18cf581afe37e64b2aee04fda4f407f215485ba"
URL = "https://github.com/ollama/ollama/releases/download/v0.40.12/ollama-linux-amd64.tar.zst"
PAYLOAD = b"verified local runtime fixture\n" * 1024


@pytest.mark.parametrize("mode,expected_attempts,expected_success", [
    ("recover", 2, True),
    ("always-reset", 3, False),
    ("wrong-hash", 1, False),
])
def test_runtime_download_reset_and_checksum(tmp_path, mode, expected_attempts, expected_success):
    attempts = []

    class Handler(socketserver.BaseRequestHandler):
        def handle(self):
            self.request.settimeout(3)
            request = b""
            while b"\r\n\r\n" not in request:
                chunk = self.request.recv(4096)
                if not chunk:
                    return
                request += chunk
            attempts.append(request.split(b"\r\n", 1)[0])
            body = PAYLOAD if mode != "wrong-hash" else b"x" * len(PAYLOAD)
            self.request.sendall(b"HTTP/1.1 200 OK\r\nConnection: close\r\nContent-Length: "
                                 + str(len(body)).encode() + b"\r\n\r\n")
            if mode == "always-reset" or (mode == "recover" and len(attempts) == 1):
                self.request.sendall(body[:512])
                self.request.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
                return
            self.request.sendall(body)

    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    job = workflow["jobs"]["real-ollama-integration"]
    step = next(s for s in job["steps"] if s.get("name") == "Download and verify the tested Ollama runtime")
    shell = step["run"].split('tar --zstd', 1)[0]
    assert URL in shell and PIN in shell
    assert "--retry 2" in shell and "--max-time 300" in shell
    class Server(socketserver.TCPServer):
        def shutdown_request(self, request):
            # Do not send a graceful FIN before the requested abortive close.
            self.close_request(request)

    with Server(("127.0.0.1", 0), Handler) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            shell = shell.replace(URL, f"http://127.0.0.1:{server.server_address[1]}/runtime")
            shell = shell.replace(PIN, hashlib.sha256(PAYLOAD).hexdigest())
            result = subprocess.run(["bash", "-c", shell], env={**os.environ, "RUNNER_TEMP": str(tmp_path),
                                    "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"},
                                    capture_output=True, text=True, timeout=20)
        finally:
            server.shutdown()
            thread.join(timeout=3)
    assert (result.returncode == 0) == expected_success, result.stderr
    assert len(attempts) == expected_attempts, result.stderr
    if expected_success:
        assert (tmp_path / "linkscr-ollama.tar.zst").read_bytes() == PAYLOAD
    elif mode == "wrong-hash":
        assert "FAILED" in result.stdout
    else:
        assert result.returncode in (18, 56), result.stderr
