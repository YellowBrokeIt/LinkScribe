"""Exercise the installed bundle over loopback, with a pre-provisioned speech model."""
from __future__ import annotations

import io
import json
import os
from pathlib import Path
import re
import sys
import time
import urllib.request
import uuid
import zipfile


URL = 'http://127.0.0.1:8765'
FORMATS = ('txt', 'srt', 'vtt', 'json', 'zip')


def upload_request(sample: Path, model: str = 'tiny') -> urllib.request.Request:
    boundary = uuid.uuid4().hex
    body = bytearray()
    for key, value in {'consent': 'true', 'model': model, 'language': 'en'}.items():
        body.extend(f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{value}\r\n'.encode())
    body.extend(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="spoken.wav"\r\nContent-Type: audio/wav\r\n\r\n'.encode())
    body.extend(sample.read_bytes())
    body.extend(f'\r\n--{boundary}--\r\n'.encode())
    return urllib.request.Request(URL + '/api/upload', data=body,
                                  headers={'Content-Type': f'multipart/form-data; boundary={boundary}'})


def exercise(sample: Path, launcher, root: Path) -> dict:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def read(path_or_request):
        request = URL + path_or_request if isinstance(path_or_request, str) else path_or_request
        with opener.open(request, timeout=15) as response:
            assert response.status == 200
            return response.read()

    def record_exports(item):
        exports = {fmt: read(f'/api/library/{item}/download/{fmt}') for fmt in FORMATS}
        assert all(exports.values())
        text = exports['txt'].decode('utf-8')
        words = set(re.findall(r'[a-z]+', text.lower()))
        assert len(words & {'hello', 'recognition', 'test', 'speaking', 'words'}) >= 4, text
        with zipfile.ZipFile(io.BytesIO(exports['zip'])) as archive:
            assert archive.namelist() and archive.testzip() is None
        return exports

    def transcribe(model):
        job = json.loads(read(upload_request(sample, model)))['id']
        deadline = time.monotonic() + 240
        while time.monotonic() < deadline:
            current = json.loads(read(f'/api/jobs/{job}'))
            if current['status'] in ('done', 'error'):
                return current
            time.sleep(1)
        raise AssertionError(f'Packaged speech transcription timed out ({model})')

    assert not launcher.probe(root), 'Expected a free port'
    first = launcher.ensure_server(root)
    assert first is not None, 'Expected an owned server'
    try:
        # Only Tiny was provisioned in the isolated cache. A missing Base
        # model must fail clearly without saving a partial library record.
        missing = transcribe('base')
        assert missing['status'] == 'error' and not missing['library_id'], missing
        assert 'speech model (base) is not cached for offline use' in missing['error'], missing
        assert json.loads(read('/api/library')) == {'items': [], 'next_cursor': None}
        current = transcribe('tiny')
        assert current['status'] == 'done', current
        item = current['library_id']
        record = json.loads(read(f'/api/library/{item}'))
        assert record['segments'] and all(s.get('text') for s in record['segments'])
        before = record_exports(item)
    finally:
        launcher._stop_owned_child(first)

    second = launcher.ensure_server(root)
    assert second is not None, 'Expected a new owned process after restart'
    try:
        assert json.loads(read(f'/api/library/{item}')) == record
        after = record_exports(item)
        # ZIP container metadata may vary; all standalone export bytes must persist.
        assert all(before[fmt] == after[fmt] for fmt in FORMATS if fmt != 'zip')
    finally:
        launcher._stop_owned_child(second)
    return {'upload': True, 'restart': True, 'missing_model_recovery': True,
            'missing_model_error': missing['error'], 'formats': list(FORMATS),
            'language': record['language'], 'segments': len(record['segments']),
            'transcript': after['txt'].decode('utf-8')}


def main():
    assert os.environ.get('HF_HUB_OFFLINE') == '1', 'Run with cached model and Hub offline mode'
    import desktop_launcher as launcher
    sample = Path(sys.argv[1])
    assert sample.is_file() and sample.stat().st_size > 250
    print(json.dumps(exercise(sample, launcher, Path.cwd()), ensure_ascii=False))


if __name__ == '__main__':
    main()
