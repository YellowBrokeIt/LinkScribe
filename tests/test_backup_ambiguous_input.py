"""Malformed archives must fail atomically rather than silently select values."""
import hashlib
import io
import json
import struct
import zipfile

import pytest
from fastapi.testclient import TestClient

import app
import library
import library_backup
from test_backup_validation import record


@pytest.fixture
def site(monkeypatch, tmp_path):
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    app.jobs.clear()
    app.batches.clear()
    with TestClient(app.app, raise_server_exceptions=False) as client:
        yield client
    app.jobs.clear()
    app.batches.clear()


def bundle(payload_transform=lambda x: x, manifest_transform=lambda x: x,
           member_name='manifest.json'):
    payload = json.dumps({'format': library_backup.FORMAT, 'version': 2,
                          'records': [record(), record('b' * 32)]}).encode()
    payload = payload_transform(payload)
    manifest = json.dumps({'format': library_backup.FORMAT, 'version': 2,
                           'records': 2, 'sha256': hashlib.sha256(payload).hexdigest()}).encode()
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w', zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(member_name, manifest_transform(manifest))
        archive.writestr('transcripts.json', payload)
    return stream.getvalue()


def malformed_name(*, central):
    archive = bytearray(bundle())
    off = archive.index(b'PK\x01\x02' if central else b'PK\x03\x04')
    flags_offset = off + (8 if central else 6)
    flags = struct.unpack_from('<H', archive, flags_offset)[0]
    struct.pack_into('<H', archive, flags_offset, flags | 0x800)
    archive[off + (46 if central else 30)] = 0xff
    return bytes(archive)


def nul_alias():
    # ZipFile truncates a name at NUL; preserve original length/CRC/offsets.
    return bundle(member_name='manifest.jsonXhidden').replace(
        b'manifest.jsonXhidden', b'manifest.json\x00hidden')


@pytest.mark.parametrize('content', [
    lambda: bundle(manifest_transform=lambda p: p.replace(b'"version": 2', b'"version": 1, "version": 2', 1)),
    lambda: bundle(payload_transform=lambda p: p.replace(b'"version": 2', b'"version": 1, "version": 2', 1)),
    lambda: bundle(payload_transform=lambda p: p.replace(b'"title":', b'"title": "lost value", "title":', 1)),
    lambda: bundle(payload_transform=lambda p: p.replace(b'"start": 0.0', b'"start": 5, "start": 0.0', 1)),
    lambda: malformed_name(central=True),
    lambda: malformed_name(central=False),
    nul_alias,
], ids=['duplicate-manifest', 'duplicate-payload', 'duplicate-record', 'duplicate-segment',
        'invalid-central-utf8', 'invalid-local-utf8', 'nul-name-alias'])
def test_ambiguous_or_malformed_archive_rejected_atomically(site, content):
    kept = 'f' * 32
    library.save(kept, 'uploaded:kept.wav', 'Keep this', 'el', 'local_audio_ai',
                 [{'start': 0, 'end': 1, 'text': 'Διατήρηση'}])
    before = library.get(kept)
    response = site.post('/api/library/restore', files={'file': ('bad.zip', content(), 'application/zip')})
    assert response.status_code == 400, response.text
    assert library.get('a' * 32) is None
    assert library.get('b' * 32) is None
    assert library.get(kept) == before
    # A failed import must not leave the application/library unusable.
    valid = site.post('/api/library/restore', files={'file': ('good.zip', bundle(), 'application/zip')})
    assert valid.status_code == 200, valid.text
    assert valid.json()['imported'] == 2
    assert library.get(kept) == before
    assert site.get('/api/library/backup').status_code == 200
