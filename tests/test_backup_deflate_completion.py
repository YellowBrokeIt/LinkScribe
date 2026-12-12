import io
import struct
import zipfile
import zlib
import random
import pytest
import hashlib
import json

import library
import library_backup as backup


def read_member(raw, name):
    with io.BytesIO(raw) as stream, zipfile.ZipFile(stream) as archive:
        info = archive.getinfo(name)
        return backup._read_bounded_zip_member(archive, info, stream)


def make_zip(data, codec, descriptor=False, prefix=b''):
    class NonSeekable(io.BytesIO):
        def seek(self, *_args):
            raise OSError('nonseekable')
    stream = NonSeekable() if descriptor else io.BytesIO()
    stream.write(prefix)
    with zipfile.ZipFile(stream, 'w') as archive:
        archive.writestr('manifest.json', b'{"valid":true}', compress_type=zipfile.ZIP_DEFLATED)
        archive.writestr('transcripts.json', data, compress_type=codec)
    return stream.getvalue()


def corrupt_deflate(raw, name, transform):
    # Rewrite a seekable ZIP's actual compressed member and all affected
    # directory offsets/sizes. Preserve the plaintext length and CRC.
    raw = bytearray(raw)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        info = archive.getinfo(name)
        infos = archive.infolist()
    header = info.header_offset
    n, extra = struct.unpack_from('<HH', raw, header + 26)
    start = header + 30 + n + extra
    end = start + info.compress_size
    old = bytes(raw[start:end])
    new = transform(old)
    delta = len(new) - len(old)
    eocd = raw.rindex(b'PK\x05\x06')
    central = struct.unpack_from('<I', raw, eocd + 16)[0]
    raw[start:end] = new
    eocd += delta
    central += delta
    struct.pack_into('<I', raw, header + 18, len(new))
    struct.pack_into('<I', raw, eocd + 16, central)
    for member in infos:
        assert raw[central:central + 4] == b'PK\x01\x02'
        if member.filename == name:
            struct.pack_into('<I', raw, central + 20, len(new))
        if member.header_offset > header:
            struct.pack_into('<I', raw, central + 42, member.header_offset + delta)
        n, extra, comment = struct.unpack_from('<HHH', raw, central + 28)
        central += 46 + n + extra + comment
    return bytes(raw)


@pytest.mark.parametrize('name', ['manifest.json','transcripts.json'])
@pytest.mark.parametrize('kind', ['missing_end', 'trailing_bytes', 'second_stream', 'large_trailer'])
def test_invalid_deflate(name,kind):
    raw=make_zip(b'{"data":"hello world"}',zipfile.ZIP_DEFLATED)
    expected=read_member(raw,name)
    def change(comp):
        if kind=='missing_end':
            altered=comp[:-1]
        elif kind=='trailing_bytes':
            altered=comp+b'junk'
        elif kind=='second_stream':
            compressor=zlib.compressobj(wbits=-15)
            altered=comp+compressor.compress(b'extra')+compressor.flush()
        else:
            altered=comp+b'x'*131072
        probe=zlib.decompressobj(-15)
        assert probe.decompress(altered)==expected
        assert not probe.eof or probe.unused_data
        return altered
    damaged=corrupt_deflate(raw,name,change)
    with pytest.raises(backup.BackupError):
        read_member(damaged,name)


@pytest.mark.parametrize('size', [0,1,65535,65536,65537,131072,131073, 1024*1024])
@pytest.mark.parametrize('codec', [zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED])
@pytest.mark.parametrize('descriptor', [False,True])
@pytest.mark.parametrize('entropy', ['low','high'])
def test_valid_zip(size,codec,descriptor,entropy):
    data=(b'abcde'*((size+4)//5))[:size] if entropy=='low' else random.Random(42).randbytes(size)
    raw=make_zip(data,codec,descriptor)
    assert read_member(raw,'transcripts.json')==data
    assert read_member(raw,'manifest.json')==b'{"valid":true}'


def valid_backup(identifier):
    row = {'id': identifier, 'source': 'uploaded:fixture.wav', 'title': 'Δοκιμή',
           'language': 'el', 'method': 'fixture', 'created_at': 10, 'updated_at': 11,
           'segments': [{'start': 0, 'end': 1.25, 'text': 'Γεια σου', 'speaker': 'Ομιλητής 1'}],
           'translations': {'en': [{'start': 0, 'end': 1.25, 'text': 'Hello'}]},
           'summary': {'summary': 'Greeting', 'key_points': [], 'chapters': [{'start': 0, 'title': 'Αρχή'}]}}
    payload = json.dumps({'format': backup.FORMAT, 'version': 2, 'records': [row]}, ensure_ascii=False).encode()
    manifest = json.dumps({'format': backup.FORMAT, 'version': 2, 'records': 1,
                           'sha256': hashlib.sha256(payload).hexdigest()}).encode()
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('manifest.json', manifest)
        archive.writestr('transcripts.json', payload)
    return stream.getvalue()


@pytest.mark.parametrize('name', ['manifest.json', 'transcripts.json'])
@pytest.mark.parametrize('kind', ['missing_end', 'trailing_bytes'])
def test_invalid_backup_never_touches_existing_library(tmp_path, monkeypatch, name, kind):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    assert backup.restore_backup(valid_backup('a' * 32))['imported'] == 1
    def rows():
        conn = library._connect()
        try:
            return [dict(row) for row in conn.execute('SELECT * FROM transcripts ORDER BY id')]
        finally:
            conn.close()
    before = rows()
    good = valid_backup('b' * 32)
    with zipfile.ZipFile(io.BytesIO(good)) as archive:
        expected = archive.read(name)
    def change(comp):
        altered = comp[:-1] if kind == 'missing_end' else comp + b'extra'
        probe = zlib.decompressobj(-15)
        assert probe.decompress(altered) == expected
        assert not probe.eof or probe.unused_data
        return altered
    damaged = corrupt_deflate(good, name, change)
    with monkeypatch.context() as patch:
        patch.setattr(library, '_connect', lambda: pytest.fail('Damaged ZIP reached SQLite'))
        with pytest.raises(backup.BackupError):
            backup.restore_backup(damaged)
    assert rows() == before
    assert backup.restore_backup(good)['imported'] == 1
    saved = rows()
    exported, count = backup.make_backup()
    assert count == 2
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'restored.sqlite3')
    assert backup.restore_backup(exported)['imported'] == 2
    assert rows() == saved
