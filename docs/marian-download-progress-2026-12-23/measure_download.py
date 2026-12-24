"""Measure the downloader alone over a real local HTTP connection, no models."""
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading

BLOCK = bytes(range(256)) * 4096
BLOCKS = 64
SIZE = len(BLOCK) * BLOCKS
h = hashlib.sha256()
for _ in range(BLOCKS):
    h.update(BLOCK)
SHA = h.hexdigest()
CHILD = '''import hashlib, importlib.util, json, pathlib, resource, sys, time
source, url, size, expected, target = sys.argv[1:]
spec = importlib.util.spec_from_file_location('measured_marian', source)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
start = time.monotonic()
m._download_archive({'url': url, 'archive_bytes': int(size), 'archive_sha256': expected}, pathlib.Path(target))
elapsed = time.monotonic() - start
peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
actual = m._sha256(pathlib.Path(target))
assert actual == expected and pathlib.Path(target).stat().st_size == int(size)
print(json.dumps({'elapsed_seconds': round(elapsed, 4), 'peak_process_rss_kib': peak, 'bytes': int(size), 'sha256': actual}))
'''


def measure(source, framing, destination):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            if framing == 'length':
                self.send_header('Content-Length', str(SIZE))
            else:
                self.send_header('Transfer-Encoding', 'chunked')
            self.end_headers()
            for _ in range(BLOCKS):
                if framing == 'chunked':
                    self.wfile.write(f'{len(BLOCK):x}\r\n'.encode())
                self.wfile.write(BLOCK)
                if framing == 'chunked':
                    self.wfile.write(b'\r\n')
            if framing == 'chunked':
                self.wfile.write(b'0\r\n\r\n')

        def log_message(self, *_):
            pass

    with HTTPServer(('127.0.0.1', 0), Handler) as server:
        thread = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': .01})
        thread.start()
        try:
            result = subprocess.run([sys.executable, '-c', CHILD, str(source),
                                     f'http://127.0.0.1:{server.server_port}/owned.zip',
                                     str(SIZE), SHA, str(destination)], check=True,
                                    capture_output=True, text=True, timeout=30)
            return json.loads(result.stdout)
        finally:
            server.shutdown()
            thread.join(timeout=5)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as temporary:
        for framing in ('length', 'chunked'):
            for label, source in zip(('parent', 'candidate'), sys.argv[1:]):
                result = measure(Path(source).resolve(), framing, Path(temporary) / f'{label}-{framing}.zip')
                print(json.dumps({'label': label, 'framing': framing, **result}), flush=True)
