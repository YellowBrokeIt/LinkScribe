"""Exercise real ASGI multipart parsing, including overflow spool cleanup."""
import asyncio
import json
from tempfile import SpooledTemporaryFile

import pytest
from fastapi import FastAPI, File, HTTPException, UploadFile
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette import formparsers

from app import _MultipartBodyLimit, _multipart_http_error


LIMIT = 512
DETAIL = "Upload envelope too large."
BOUNDARY = b"linkscr-test"
PREFIX = (b"--" + BOUNDARY + b'\r\nContent-Disposition: form-data; name="file"; '
          b'filename="clip.wav"\r\nContent-Type: audio/wav\r\n\r\n')
SUFFIX = b"\r\n--" + BOUNDARY + b"--\r\n"


def make_app():
    app = FastAPI()
    app.add_middleware(_MultipartBodyLimit, limits={"/upload": (LIMIT, DETAIL),
                                                   "/restore": (LIMIT, DETAIL)})
    app.add_exception_handler(StarletteHTTPException, _multipart_http_error)
    calls = []

    @app.post("/upload")
    @app.post("/restore")
    @app.post("/unlimited")
    async def upload(file: UploadFile = File(...)):
        data = await file.read()
        calls.append(data)
        if data == b"bad":
            raise HTTPException(400, "Ordinary application error")
        return {"bytes": len(data)}

    return app, calls


def request(app, path, chunks, declared=None):
    sent, reads = [], []
    headers = [(b"content-type", b"multipart/form-data; boundary=" + BOUNDARY)]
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


@pytest.mark.parametrize("path", ["/upload", "/restore"])
def test_declared_oversize_never_reads_or_reserves(path):
    app, calls = make_app()
    assert request(app, path, [b"unused"], LIMIT + 1) == (413, {"detail": DETAIL}, [])
    assert calls == []


@pytest.mark.parametrize("declared", [None, 1])
def test_stream_overflow_stops_and_closes_partial_spool(monkeypatch, declared):
    app, calls = make_app()
    spools = []

    def spool(*args, **kwargs):
        file = SpooledTemporaryFile(*args, **kwargs)
        file.rollover()  # exercise a real on-disk temporary file
        spools.append(file)
        return file

    monkeypatch.setattr(formparsers, "SpooledTemporaryFile", spool)
    chunks = [PREFIX + b"a" * 32, b"b" * LIMIT, b"not read" + SUFFIX]
    assert request(app, "/upload", chunks, declared) == (413, {"detail": DETAIL}, [0, 1])
    assert calls == []
    assert len(spools) == 1 and spools[0].closed


@pytest.mark.parametrize("declared", [None, LIMIT])
def test_exact_envelope_limit_preserves_file(declared):
    app, calls = make_app()
    payload = b"a" * (LIMIT - len(PREFIX) - len(SUFFIX))
    assert request(app, "/upload", [PREFIX + payload[:10], payload[10:] + SUFFIX], declared) == (
        200, {"bytes": len(payload)}, [0, 1])
    assert calls == [payload]


def test_ordinary_application_error_unchanged():
    app, calls = make_app()
    assert request(app, "/upload", [PREFIX + b"bad" + SUFFIX]) == (
        400, {"detail": "Ordinary application error"}, [0])
    assert calls == [b"bad"]


def test_unrelated_route_not_limited():
    app, calls = make_app()
    payload = b"a" * LIMIT
    assert request(app, "/unlimited", [PREFIX + payload + SUFFIX], LIMIT + len(PREFIX) + len(SUFFIX)) == (
        200, {"bytes": LIMIT}, [0])
    assert calls == [payload]
