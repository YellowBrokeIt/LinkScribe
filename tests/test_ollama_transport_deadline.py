"""Exercise the local model HTTP transport using real loopback sockets."""
from contextlib import contextmanager
import http.server
import json
import threading
import time
import urllib.error

import pytest

import enhancements as e


@contextmanager
def server(monkeypatch, respond):
    requests = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def reply(self):
            body = self.rfile.read(int(self.headers.get('Content-Length', '0')))
            requests.append((self.command, self.path, body))
            try:
                respond(self.connection)
            except OSError:
                # A deadline is allowed to close only this client's connection.
                pass

        do_GET = do_POST = reply

    with http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler) as httpd:
        httpd.daemon_threads = True
        monkeypatch.setattr(e, '_ollama_url', lambda: f'http://127.0.0.1:{httpd.server_port}')
        worker = threading.Thread(target=httpd.serve_forever, kwargs={'poll_interval': .02}, daemon=True)
        worker.start()
        try:
            yield requests
        finally:
            httpd.shutdown()
            worker.join()


def send(body, *, headers=None, status=b'200 OK'):
    if headers is None:
        headers = b'Content-Length: ' + str(len(body)).encode() + b'\r\n'
    return b'HTTP/1.0 ' + status + b'\r\n' + headers + b'\r\n' + body


@pytest.mark.parametrize('phase', ['headers', 'body', 'chunked'])
def test_dripping_response_cannot_extend_total_deadline(monkeypatch, phase):
    # Each byte arrives well within the socket idle timeout, but completing
    # the whole response would take much longer than the request deadline.
    body = b'{"models": []}'
    if phase == 'headers':
        head, tail = b'HTTP/1.0 200 OK\r\nX-Slow: ', b'x' * 24 + b'\r\n\r\n' + body
    elif phase == 'body':
        body = b' ' * 24 + body
        head, tail = send(b'', headers=b'Content-Length: ' + str(len(body)).encode() + b'\r\n'), body
    else:
        head = b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n'
        tail = b''.join(b'1\r\n' + bytes([v]) + b'\r\n' for v in b' ' * 24 + body) + b'0\r\n\r\n'

    def reply(sock):
        sock.sendall(head)
        for byte in tail:
            time.sleep(.04)
            sock.sendall(bytes([byte]))

    with server(monkeypatch, reply) as requests:
        start = time.monotonic()
        with pytest.raises(TimeoutError):
            e.local_ollama_json('/api/tags', timeout=.25)
        assert time.monotonic() - start < .9
        assert requests == [('GET', '/api/tags', b'')]


@pytest.mark.parametrize('chunked', [False, True])
def test_truncated_framing_cannot_admit_valid_json_prefix(monkeypatch, chunked):
    body = b'{"models": []}'
    if chunked:
        response = (b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n'
                    + f'{len(body):x}\r\n'.encode() + body + b'\r\n')  # missing zero chunk
    else:
        response = send(body, headers=b'Content-Length: 100\r\n')
    with server(monkeypatch, lambda sock: sock.sendall(response)):
        with pytest.raises(ValueError):
            e.local_ollama_json('/api/tags')


@pytest.mark.parametrize('framing', ['length', 'close', 'chunked'])
def test_complete_response_and_request_contract_preserved(monkeypatch, framing):
    result = {'message': {'content': '{"summary":"Η ομάδα συμφώνησε."}'}, 'done': True}
    body = json.dumps(result, ensure_ascii=False).encode()
    if framing == 'length':
        response = send(body)
    elif framing == 'close':
        response = send(body, headers=b'')
    else:
        response = (b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n'
                    + f'{len(body):x}\r\n'.encode() + body + b'\r\n0\r\n\r\n')
    payload = {'messages': [{'role': 'user', 'content': 'Πηγή'}]}
    with server(monkeypatch, lambda sock: sock.sendall(response)) as requests:
        assert e.local_ollama_json('/api/chat', payload) == result
        assert len(requests) == 1
        method, path, raw = requests[0]
        assert (method, path, json.loads(raw)) == ('POST', '/api/chat', payload)


@pytest.mark.parametrize('status', [b'302 Found', b'404 Not Found', b'500 Server Error'])
def test_http_status_is_preserved_without_reading_error_body(monkeypatch, status):
    response = send(b'', status=status, headers=b'Content-Length: 0\r\nLocation: http://example.invalid/\r\n')
    with server(monkeypatch, lambda sock: sock.sendall(response)) as requests:
        with pytest.raises(urllib.error.HTTPError) as err:
            e.local_ollama_json('/api/tags')
        assert err.value.code == int(status[:3])
        assert requests == [('GET', '/api/tags', b'')]


def test_existing_body_limit_still_rejects_oversize(monkeypatch):
    monkeypatch.setattr(e, 'MAX_OLLAMA_RESPONSE_BYTES', 32)
    with server(monkeypatch, lambda sock: sock.sendall(send(b' ' * 40))):
        with pytest.raises(e.EnhancementError, match='oversized'):
            e.local_ollama_json('/api/tags')


def test_invalid_framing_has_readable_model_error(monkeypatch):
    body = b'{"message":{"content":"{}"},"done":true}'
    response = send(body, headers=b'Content-Length: 100\r\n')
    with server(monkeypatch, lambda sock: sock.sendall(response)):
        with pytest.raises(e.EnhancementError, match='invalid JSON response'):
            e._ollama({'messages': []})


def test_rejected_indexed_trial_output_remains_rejected(monkeypatch):
    # Exact message content from hosted experiment 49185074466, artifact
    # 16705727509. Do not repair or accept the partial model output.
    raw = ('{"sentences": ["Ομάδα παραλαμβάνει 96 αρχεία από παλιές συλλογές για ψηφιακό φωτογραφικό αρχείο."], '
           '"summary_ids": [1], "summary": "Ομάδα παραλαμβάνει 96 αρχεία από παλιές συ.»" ], "summary_ids": [1] }')
    response = send(json.dumps({'message': {'content': raw}, 'done': True,
                                'done_reason': 'stop'}, ensure_ascii=False).encode())
    with server(monkeypatch, lambda sock: sock.sendall(response)):
        with pytest.raises(e.EnhancementError, match='invalid JSON response'):
            e._ollama({'messages': []})
