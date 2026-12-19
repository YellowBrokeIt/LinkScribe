"""Exercise real HTTP framing failures without downloading model weights."""
from contextlib import contextmanager
import hashlib
import http.client
from http.server import BaseHTTPRequestHandler, HTTPServer
import threading

import pytest

import marian_translation as mt


@contextmanager
def model_endpoint(framing):
    body = b"model archive bytes"

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            if framing == "length-short":
                self.send_header("Content-Length", str(len(body)))
                payload = body[:5]
            else:
                self.send_header("Transfer-Encoding", "chunked")
                if framing == "chunk-short":
                    payload = b"100\r\n" + body
                elif framing == "chunk-invalid":
                    payload = b"invalid\r\n" + body
                else:
                    payload = f"{len(body):x}\r\n".encode() + body + b"\r\n0\r\n\r\n"
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *_args):
            pass

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        try:
            yield {"url": f"http://127.0.0.1:{server.server_port}/model.zip",
                   "archive_bytes": len(body), "archive_sha256": hashlib.sha256(body).hexdigest()}, body
        finally:
            server.shutdown()
            thread.join(timeout=5)
            assert not thread.is_alive()


@pytest.mark.parametrize("framing", ["chunk-short", "chunk-invalid"])
def test_chunk_protocol_failure_is_actionable(tmp_path, framing):
    with model_endpoint(framing) as (spec, _):
        with pytest.raises(mt.TranslationError, match="Check the connection and retry") as failure:
            mt._download_archive(spec, tmp_path / "broken.zip")
        assert isinstance(failure.value.__cause__, http.client.HTTPException)
    # A fresh request can still install the exact expected bytes.
    with model_endpoint("valid") as (spec, body):
        mt._download_archive(spec, tmp_path / "retry.zip")
        assert (tmp_path / "retry.zip").read_bytes() == body


def test_short_content_length_still_rejects_checksum(tmp_path):
    with model_endpoint("length-short") as (spec, _):
        with pytest.raises(mt.TranslationError, match="checksum"):
            mt._download_archive(spec, tmp_path / "broken.zip")


def test_valid_chunked_response_preserves_exact_bytes(tmp_path):
    with model_endpoint("valid") as (spec, body):
        mt._download_archive(spec, tmp_path / "model.zip")
        assert (tmp_path / "model.zip").read_bytes() == body
