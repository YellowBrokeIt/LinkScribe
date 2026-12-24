"""Bound link/batch forms before parser allocation or queue reservation."""
import asyncio
import json
from urllib.parse import urlencode

import pytest
from fastapi import FastAPI, Form, HTTPException
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import app as production_app, _MultipartBodyLimit, _multipart_http_error

LIMIT = 1024 * 1024
DETAIL = "Link or batch form exceeds the 1 MiB request limit."
PATHS = ("/api/link", "/api/batch")


def make_app():
    # Exercise the actual production configuration and real FastAPI parser,
    # but never schedule a downloader or model invocation.
    middleware = next(m for m in production_app.user_middleware if m.cls is _MultipartBodyLimit)
    app = FastAPI()
    app.add_middleware(_MultipartBodyLimit, **middleware.kwargs)
    app.add_exception_handler(StarletteHTTPException, _multipart_http_error)
    calls = []

    def accept(value):
        calls.append(value)
        if value == "bad":
            raise HTTPException(400, "Ordinary validation error")
        return {"length": len(value)}

    @app.post("/api/link")
    async def submit_link(url: str = Form(...)):
        return accept(url)

    @app.post("/api/batch")
    async def submit_batch(urls: str = Form(...)):
        return accept(urls)

    return app, calls


def request(app, path, chunks, declared=None, content_type=b"application/x-www-form-urlencoded"):
    sent, reads = [], []
    headers = [(b"content-type", content_type)]
    if declared is not None:
        headers.append((b"content-length", str(declared).encode()))
    scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
             "method": "POST", "scheme": "http", "path": path, "root_path": "",
             "raw_path": path.encode(), "query_string": b"", "headers": headers,
             "client": ("127.0.0.1", 12345), "server": ("testserver", 80)}
    pending = iter(enumerate(chunks))

    async def receive():
        i, chunk = next(pending)
        reads.append(i)
        return {"type": "http.request", "body": chunk, "more_body": i + 1 < len(chunks)}

    async def send(message):
        sent.append(message)

    asyncio.run(app(scope, receive, send))
    status = next(m["status"] for m in sent if m["type"] == "http.response.start")
    body = b"".join(m.get("body", b"") for m in sent if m["type"] == "http.response.body")
    return status, json.loads(body), reads


@pytest.mark.parametrize("path", PATHS)
def test_declared_overflow_rejected_without_receiving(path):
    app, calls = make_app()
    assert request(app, path, [b"unused"], LIMIT + 1) == (413, {"detail": DETAIL}, [])
    assert calls == []


@pytest.mark.parametrize("path", PATHS)
@pytest.mark.parametrize("declared", [None, 1])
def test_streamed_urlencoded_overflow(path, declared):
    app, calls = make_app()
    key = b"url=" if path.endswith("/link") else b"urls="
    chunks = [key + b"a" * 32, b"b" * LIMIT, b"not read"]
    assert request(app, path, chunks, declared) == (413, {"detail": DETAIL}, [0, 1])
    assert calls == []


@pytest.mark.parametrize("path", PATHS)
def test_streamed_multipart_overflow(path):
    app, calls = make_app()
    key = b"url" if path.endswith("/link") else b"urls"
    prefix = b'--test\r\nContent-Disposition: form-data; name="' + key + b'"\r\n\r\n'
    extra = b'\r\n--test\r\nContent-Disposition: form-data; name="ignored"\r\n\r\n'
    # Each part is below Starlette's individual field limit; only their
    # aggregate crosses the envelope cap.
    chunks = [prefix + b"a" * (LIMIT // 2), extra + b"b" * (LIMIT // 2), b"\r\n--test--\r\n"]
    assert request(app, path, chunks, content_type=b"multipart/form-data; boundary=test") == (
        413, {"detail": DETAIL}, [0, 1])
    assert calls == []


@pytest.mark.parametrize("path", PATHS)
def test_ordinary_forms_and_errors_preserved(path):
    app, calls = make_app()
    key = "url" if path.endswith("/link") else "urls"
    count = 1 if key == "url" else 20
    urls = "\n".join(f"https://youtu.be/{n:011d}" for n in range(count))
    body = urlencode({key: urls, "consent": "true", "language": "el"}).encode()
    assert request(app, path, [body], len(body)) == (200, {"length": len(urls)}, [0])
    assert request(app, path, [(key + "=bad").encode()]) == (400, {"detail": "Ordinary validation error"}, [0])
    assert calls == [urls, "bad"]


def test_worst_case_encoding_of_existing_batch_text_limit_fits():
    app, calls = make_app()
    # Each non-BMP character takes four UTF-8 bytes / twelve percent-encoded
    # bytes. This is a parser-envelope check, not a valid source URL list.
    text = "😀" * 50000
    body = urlencode({"urls": text, "consent": "true", "language": "el"}).encode()
    assert len(body) < LIMIT
    assert request(app, "/api/batch", [body], len(body)) == (200, {"length": 50000}, [0])
    assert calls == [text]


def test_exact_envelope_boundary():
    app, calls = make_app()
    body = b"urls=" + b"a" * (LIMIT - len(b"urls="))
    assert request(app, "/api/batch", [body[:128], body[128:]], LIMIT) == (
        200, {"length": len(body) - len(b"urls=")}, [0, 1])
    assert len(calls) == 1
