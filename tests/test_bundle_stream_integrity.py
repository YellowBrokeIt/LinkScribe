"""Verify streamed bundle descriptors and alternate compressed member boundaries."""
import io
import struct
import zipfile
import zlib

import pytest
from test_linux_bundle import bundle, candidate, pytestmark


class Unseekable(io.BytesIO):
    def seek(self, *args):
        raise OSError('streaming destination')

    def tell(self):
        raise OSError('streaming destination')


def streamed(tmp_path, codec, zip64):
    raw = Unseekable()
    with zipfile.ZipFile(tmp_path / 'bundle.zip') as src, zipfile.ZipFile(raw, 'w', compression=codec) as dst:
        for entry in src.infolist():
            with dst.open(entry.filename, 'w', force_zip64=zip64) as member:
                member.write(src.read(entry))
    return raw.getvalue()


def descriptor_location(raw, name):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        info = archive.getinfo(name)
        n, x = struct.unpack_from('<HH', raw, info.header_offset + 26)
        offset = info.header_offset + 30 + n + x + info.compress_size
        assert raw[offset:offset+4] == b'PK\x07\x08'
        return offset


@pytest.mark.parametrize('codec', [zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED, zipfile.ZIP_BZIP2, zipfile.ZIP_LZMA])
@pytest.mark.parametrize('zip64', [False, True])
def test_streamed_bundle_valid(candidate, tmp_path, codec, zip64):
    raw = streamed(tmp_path, codec, zip64)
    dest = tmp_path / 'checked'
    bundle.extract(io.BytesIO(raw), dest)
    assert bundle.verify(dest)
    assert (dest / 'app.py').read_bytes() == (candidate / 'app.py').read_bytes()


@pytest.mark.parametrize('zip64', [False, True])
@pytest.mark.parametrize('field', ['signature', 'crc', 'compressed', 'expanded'])
@pytest.mark.parametrize('name', ['app.py', bundle.MANIFEST])
def test_bad_streamed_descriptor_rejected(candidate, tmp_path, zip64, field, name):
    raw = bytearray(streamed(tmp_path, zipfile.ZIP_DEFLATED, zip64))
    offset = descriptor_location(raw, 'LinkScribe/' + name)
    index = {'signature': 0, 'crc': 4, 'compressed': 8, 'expanded': 16 if zip64 else 12}[field]
    raw[offset + index] ^= 1
    dest = tmp_path / 'checked'
    with pytest.raises(ValueError, match='descriptor'):
        bundle.extract(io.BytesIO(raw), dest)
    assert not dest.exists()
    assert (candidate / 'app.py').read_text() == 'fixture\n'


def test_signatureless_descriptor_valid(candidate, tmp_path):
    # Strip the optional signature while preserving physical member positions
    # by using the resulting four bytes as legal padding before the next header.
    raw = bytearray(streamed(tmp_path, zipfile.ZIP_STORED, False))
    offset = descriptor_location(raw, 'LinkScribe/app.py')
    raw[offset:offset + 16] = raw[offset + 4:offset + 16] + b'\x00' * 4
    dest = tmp_path / 'checked'
    bundle.extract(io.BytesIO(raw), dest)
    assert bundle.verify(dest)


@pytest.mark.parametrize('name', ['app.py', bundle.MANIFEST])
def test_bzip2_hidden_suffix_rejected(candidate, tmp_path, name):
    raw = io.BytesIO()
    target = 'LinkScribe/' + name
    with zipfile.ZipFile(tmp_path / 'bundle.zip') as src, zipfile.ZipFile(raw, 'w', compression=zipfile.ZIP_BZIP2) as dst:
        prefix = src.read(target)
        for info in src.infolist():
            value = src.read(info)
            if info.filename == target:
                value += b'X' * (4 * 1024 * 1024)
            dst.writestr(info.filename, value)
    with zipfile.ZipFile(raw) as archive:
        central = archive.start_dir
        info = archive.getinfo(target)
    data = bytearray(raw.getvalue())
    while True:
        n, x, c = struct.unpack_from('<HHH', data, central + 28)
        if data[central + 46:central + 46 + n].decode() == target:
            break
        central += 46 + n + x + c
    for offset in (central + 16, info.header_offset + 14):
        struct.pack_into('<III', data, offset, zlib.crc32(prefix), info.compress_size, len(prefix))
    dest = tmp_path / 'checked'
    with pytest.raises(ValueError, match='member'):
        bundle.extract(io.BytesIO(data), dest)
    assert not dest.exists()
