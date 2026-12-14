"""Real loopback regressions for unambiguous HTTP and JSON admission."""
import json

import pytest

import enhancements as e
from test_ollama_transport_deadline import send, server


BODY = b'{"message":{"content":"{}"},"done":true}'
LENGTH = str(len(BODY)).encode()


@pytest.mark.parametrize('headers', [
    b'Content-Length: ' + LENGTH + b'\r\nContent-Length: 100\r\n',
    b'Content-Length: ' + LENGTH + b', 100\r\n',
    b'Content-Length: -1\r\n',
    b'Content-Length: +' + LENGTH + b'\r\n',
    b'Content-Length: invalid\r\n',
    b'Transfer-Encoding: gzip\r\n',
    b'Transfer-Encoding: identity\r\n',
])
def test_ambiguous_or_invalid_framing_is_rejected(monkeypatch, headers):
    with server(monkeypatch, lambda sock: sock.sendall(send(BODY, headers=headers))):
        with pytest.raises(e.EnhancementError, match='invalid JSON response'):
            e._ollama({'messages': []})


@pytest.mark.parametrize('headers', [
    b'Transfer-Encoding: chunked\r\nContent-Length: 100\r\n',
    b'Transfer-Encoding: chunked\r\nTransfer-Encoding: gzip\r\n',
])
def test_conflicting_chunked_framing_is_rejected(monkeypatch, headers):
    chunked = f'{len(BODY):x}\r\n'.encode() + BODY + b'\r\n0\r\n\r\n'
    with server(monkeypatch, lambda sock: sock.sendall(send(chunked, headers=headers))):
        with pytest.raises(e.EnhancementError, match='invalid JSON response'):
            e._ollama({'messages': []})


@pytest.mark.parametrize('body', [
    b'{"done":false,"done":true,"message":{"content":"{}"}}',
    b'{"done":true,"message":{"content":"bad","content":"{}"}}',
    b'{"done_reason":"length","done_reason":"stop","message":{"content":"{}"}}',
    b'{"done":true,"message":{"content":"{}"},"total_duration":NaN}',
    b'{"done":true,"message":{"content":"{}"},"total_duration":Infinity}',
])
def test_ambiguous_outer_json_cannot_admit_model_output(monkeypatch, body):
    with server(monkeypatch, lambda sock: sock.sendall(send(body))):
        with pytest.raises(e.EnhancementError, match='invalid JSON response'):
            e._ollama({'messages': []})


@pytest.mark.parametrize('body', [b'[]', b'null', b'{"models":[],"models":[]}'])
def test_invalid_diagnostic_envelopes_raise_value_error(monkeypatch, body):
    with server(monkeypatch, lambda sock: sock.sendall(send(body))):
        with pytest.raises(ValueError):
            e.local_ollama_json('/api/tags')


@pytest.mark.parametrize('path,body', [
    ('/api/tags', {'models': [{'name': 'qwen3:4b', 'size': 100}]}),
    ('/api/version', {'version': '0.40.12'}),
    ('/api/chat', {'done': True, 'done_reason': 'unload'}),
    ('/api/chat', {'done': True, 'done_reason': 'stop',
                  'message': {'content': '{"summary":"Η ομάδα συμφώνησε."}'},
                  'total_duration': 1000}),
])
def test_normal_native_envelope_remains_supported(monkeypatch, path, body):
    raw = json.dumps(body, ensure_ascii=False).encode()
    with server(monkeypatch, lambda sock: sock.sendall(send(raw))):
        assert e.local_ollama_json(path) == body
