"""Loopback health responses must use the installation's fixed-length framing."""
from contextlib import contextmanager
import json
import socket
import threading

import pytest

from desktop_launcher import LauncherError, installation_id, probe


@contextmanager
def serve_once(response):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        listener.settimeout(3)
        errors = []

        def serve():
            try:
                with listener.accept()[0] as peer:
                    peer.settimeout(3)
                    request = bytearray()
                    while b"\r\n\r\n" not in request:
                        part = peer.recv(4096)
                        if not part:
                            raise AssertionError("incomplete request")
                        request.extend(part)
                    assert request.startswith(b"GET /health HTTP/1.1\r\n")
                    peer.sendall(response)
            except Exception as exc:
                errors.append(exc)

        worker = threading.Thread(target=serve, daemon=True)
        worker.start()
        try:
            yield listener.getsockname()[1]
        finally:
            worker.join(4)
            assert not worker.is_alive()
            assert not errors


def response_for(root, mode):
    body = json.dumps({"status": "ok", "service": "LinkScribe",
                       "installation_id": installation_id(root)}).encode()
    headers = [b"HTTP/1.1 200 OK", b"Content-Type: application/json",
               b"Connection: close", f"Content-Length: {len(body)}".encode()]
    if mode in {"chunked", "unterminated-chunked", "identity", "unknown"}:
        encoding = {"chunked": "chunked", "unterminated-chunked": "chunked",
                    "identity": "identity", "unknown": "gzip"}[mode]
        headers.append(f"Transfer-Encoding: {encoding}".encode())
    if mode in {"chunked", "unterminated-chunked"}:
        body = f"{len(body):X}\r\n".encode() + body + b"\r\n"
        if mode == "chunked":
            body += b"0\r\n\r\n"
    if mode == "duplicate-length":
        headers.append(headers[-1])
    if mode == "truncated":
        body = body[:-1]
    return b"\r\n".join(headers) + b"\r\n\r\n" + body


@pytest.mark.parametrize("mode", ["chunked", "unterminated-chunked", "identity",
                                  "unknown", "duplicate-length", "truncated"])
def test_reject_ambiguous_or_incomplete_health(tmp_path, mode):
    with serve_once(response_for(tmp_path, mode)) as port:
        with pytest.raises(LauncherError, match="occupied"):
            probe(tmp_path, port=port, timeout=2)


def test_accept_normal_fixed_length_health(tmp_path):
    with serve_once(response_for(tmp_path, "normal")) as port:
        assert probe(tmp_path, port=port, timeout=2) is True


def test_reject_other_installation(tmp_path):
    with serve_once(response_for(tmp_path / "other", "normal")) as port:
        with pytest.raises(LauncherError, match="occupied"):
            probe(tmp_path, port=port, timeout=2)
