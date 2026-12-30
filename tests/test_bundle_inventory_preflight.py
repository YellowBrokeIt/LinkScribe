"""Bound bundle inventory admission before packaging or allocating ZIP entries."""
import io
import struct
import sys
import zipfile

import pytest
from distribution import linux_bundle as bundle

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Linux bundle")


def test_builder_rejects_inventory_extractor_cannot_admit(tmp_path, monkeypatch):
    wheelhouse = tmp_path / 'wheels'
    wheelhouse.mkdir()
    for i in range(2049 - len(bundle.RUNTIME) - 1):
        (wheelhouse / f'probe{i}-1.0-py3-none-any.whl').write_bytes(b'wheel fixture')
    monkeypatch.setattr(bundle, 'git', lambda root, *args: b'a' * 40 if args[0] == 'rev-parse' else b'fixture')
    output = tmp_path / 'bundle.zip'
    with pytest.raises(ValueError, match='too many'):
        bundle.build(tmp_path, wheelhouse, output)
    assert not output.exists()


@pytest.mark.parametrize('forged', [False, True])
def test_excess_entries_rejected_before_zipfile_allocation(tmp_path, monkeypatch, forged):
    data = io.BytesIO()
    with zipfile.ZipFile(data, 'w') as archive:
        for i in range(2049):
            archive.writestr(f'LinkScribe/{i}', b'')
    raw = bytearray(data.getvalue())
    if forged:
        struct.pack_into('<HH', raw, len(raw) - 22 + 8, 2, 2)
    def forbidden(*args, **kwargs):
        pytest.fail('ZipFile constructed before oversized inventory was rejected')
    monkeypatch.setattr(zipfile.ZipFile, '_RealGetContents', forbidden)
    dest = tmp_path / 'out'
    with pytest.raises(ValueError, match='inventory'):
        bundle.extract(io.BytesIO(raw), dest)
    assert not dest.exists()


def test_excess_directory_bytes_rejected_before_zipfile_allocation(tmp_path, monkeypatch):
    data = io.BytesIO()
    with zipfile.ZipFile(data, 'w') as archive:
        for i in range(257):
            info = zipfile.ZipInfo(f'LinkScribe/{i}')
            info.comment = b'x' * 65535
            archive.writestr(info, b'')
    def forbidden(*args, **kwargs):
        pytest.fail('ZipFile constructed before oversized directory was rejected')
    monkeypatch.setattr(zipfile.ZipFile, '_RealGetContents', forbidden)
    dest = tmp_path / 'out'
    with pytest.raises(ValueError, match='inventory'):
        bundle.extract(data, dest)
    assert not dest.exists()


def test_standalone_manifest_size_checked_before_parse(tmp_path, monkeypatch):
    path = tmp_path / bundle.MANIFEST
    path.write_bytes(b' ' * (1024 * 1024 + 1))
    def forbidden(*args, **kwargs):
        pytest.fail('Oversized manifest passed to JSON parser')
    monkeypatch.setattr(bundle.json, 'loads', forbidden)
    with pytest.raises(ValueError, match='manifest exceeds'):
        bundle.verify(tmp_path)


@pytest.mark.parametrize('codec', [zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED,
                                    zipfile.ZIP_BZIP2, zipfile.ZIP_LZMA])
def test_ordinary_repacked_bundle_with_comment_and_caller_stream(tmp_path, codec):
    import hashlib
    import json
    files = {name: b'fixture' for name in bundle.RUNTIME}
    files['wheels/probe-1.0-py3-none-any.whl'] = b'wheel'
    manifest = {'format': 1, 'commit': 'a' * 40, 'target': bundle.target(),
                'files': {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}}
    data = io.BytesIO()
    with zipfile.ZipFile(data, 'w', compression=codec) as archive:
        archive.comment = b'ordinary comment'
        for name, content in files.items():
            archive.writestr('LinkScribe/' + name, content)
        archive.writestr('LinkScribe/' + bundle.MANIFEST, json.dumps(manifest))
    dest = tmp_path / 'out'
    assert bundle.extract(data, dest) == dest
    assert not data.closed and bundle.verify(dest)
    assert all((dest / name).read_bytes() == content for name, content in files.items())


def test_exact_inventory_limit_is_admitted():
    data = io.BytesIO()
    with zipfile.ZipFile(data, 'w') as archive:
        for i in range(2048):
            archive.writestr(f'LinkScribe/{i}', b'')
    with bundle._checked_bundle_zip(data) as archive:
        assert len(archive.infolist()) == 2048
    assert not data.closed


def test_zip64_trailer_is_admitted(monkeypatch):
    data = io.BytesIO()
    # Force the stdlib's real ZIP64 writer using a small owned fixture.
    monkeypatch.setattr(zipfile, 'ZIP64_LIMIT', 100)
    with zipfile.ZipFile(data, 'w') as archive:
        archive.writestr('LinkScribe/fixture', b'x' * 200)
        archive.comment = b'ZIP64 comment'
    assert b'PK\x06\x06' in data.getvalue()
    with bundle._checked_bundle_zip(data) as archive:
        assert archive.read('LinkScribe/fixture') == b'x' * 200
    assert not data.closed


@pytest.mark.parametrize('legacy_location', [False, True])
def test_zip64_preflight_location_contracts(monkeypatch, legacy_location):
    data = io.BytesIO()
    monkeypatch.setattr(zipfile, 'ZIP64_LIMIT', 100)
    with zipfile.ZipFile(data, 'w') as archive:
        archive.writestr('LinkScribe/fixture', b'x' * 200)
        archive.comment = b'ZIP64 comment'
    read_end = zipfile._EndRecData
    raw = data.getvalue()
    eocd = raw.rfind(zipfile.stringEndArchive)
    zip64_eocd = raw.rfind(zipfile.stringEndArchive64)
    calls = 0

    def read_location(stream):
        nonlocal calls
        result = read_end(stream)
        calls += 1
        if calls == 1:
            result[zipfile._ECD_LOCATION] = eocd if legacy_location else zip64_eocd
        return result

    monkeypatch.setattr(zipfile, '_EndRecData', read_location)
    with bundle._checked_bundle_zip(data) as archive:
        assert archive.read('LinkScribe/fixture') == b'x' * 200
    assert calls == 2
