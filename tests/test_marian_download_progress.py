"""Exercise bounded reads of owned HTTP response bodies, without model weights."""
from contextlib import contextmanager
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import threading
import time
from types import SimpleNamespace

import pytest

import marian_translation as mt


@contextmanager
def slow_endpoint(framing):
    body = b"abcdefghijklmnopqrst"
    sent = []
    stop = threading.Event()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            if framing == "length":
                self.send_header("Content-Length", str(len(body)))
            elif framing == "chunked":
                self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            try:
                for byte in body:
                    if stop.is_set():
                        return
                    data = bytes([byte])
                    if framing == "chunked":
                        data = b"1\r\n" + data + b"\r\n"
                    self.wfile.write(data)
                    self.wfile.flush()
                    sent.append(byte)
                    if stop.wait(0.055):
                        return
                if framing == "chunked":
                    self.wfile.write(b"0\r\n\r\n")
            except OSError:
                pass  # The downloader closed its own connection on expiry.

        def log_message(self, *_args):
            pass

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        try:
            yield {"url": f"http://127.0.0.1:{server.server_port}/owned.zip",
                   "archive_bytes": len(body), "archive_sha256": hashlib.sha256(body).hexdigest()}, sent
        finally:
            stop.set()
            server.shutdown()
            thread.join(timeout=5)
            assert not thread.is_alive()


@pytest.mark.parametrize("framing", ["length", "chunked", "close"])
def test_trickling_body_checks_deadline_before_full_transfer(tmp_path, monkeypatch, framing):
    # Accelerate only the downloader's monotonic clock. The real local HTTP
    # server sends one byte every 55 ms; 600 virtual seconds is about 0.25 s.
    start = time.monotonic()
    monkeypatch.setattr(mt, "time", SimpleNamespace(monotonic=lambda: (time.monotonic() - start) * 2400))
    with slow_endpoint(framing) as (spec, sent):
        with pytest.raises(mt.TranslationError, match="size or time limit"):
            mt._download_archive(spec, tmp_path / "partial.zip")
        assert len(sent) < spec["archive_bytes"]
        assert (tmp_path / "partial.zip").stat().st_size < spec["archive_bytes"]


def test_oversize_response_reads_at_most_one_extra_byte(tmp_path, monkeypatch):
    import io

    class Response(io.BytesIO):
        def read(self, n=-1):
            result = super().read(n)
            observed.append(len(result))
            return result

        def read1(self, n=-1):
            result = super().read(n)
            observed.append(len(result))
            return result

    observed = []
    monkeypatch.setattr(mt.urllib.request, "urlopen", lambda *_args, **_kw: Response(b"x" * 10000))
    spec = {"url": "https://example.invalid/owned.zip", "archive_bytes": 20,
            "archive_sha256": hashlib.sha256(b"x" * 20).hexdigest()}
    with pytest.raises(mt.TranslationError, match="size or time limit"):
        mt._download_archive(spec, tmp_path / "oversize.zip")
    assert sum(observed) == 21
    assert (tmp_path / "oversize.zip").stat().st_size == 0


def test_deadline_checked_at_eof(tmp_path, monkeypatch):
    import io

    class Response(io.BytesIO):
        def read(self, n=-1):
            return self.read1(n)

        def read1(self, n=-1):
            data = super().read(n)
            if not data:
                now[0] = 601
            return data

    now = [0]
    body = b"exact bytes"
    monkeypatch.setattr(mt, "time", SimpleNamespace(monotonic=lambda: now[0]))
    monkeypatch.setattr(mt.urllib.request, "urlopen", lambda *_args, **_kw: Response(body))
    spec = {"url": "https://example.invalid/owned.zip", "archive_bytes": len(body),
            "archive_sha256": hashlib.sha256(body).hexdigest()}
    with pytest.raises(mt.TranslationError, match="size or time limit"):
        mt._download_archive(spec, tmp_path / "late.zip")
