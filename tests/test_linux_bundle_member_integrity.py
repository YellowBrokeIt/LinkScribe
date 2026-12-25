"""Exercise malformed and valid bundle members using real ZIP files."""
import io
import struct
import subprocess
import zipfile
import zlib
import tracemalloc

import pytest
from test_linux_bundle import bundle, candidate, pytestmark


def _repack(tmp_path, codec, defect=None, member='app.py'):
    original = tmp_path / 'bundle.zip'
    output = tmp_path / 'repacked.zip'
    name = 'LinkScribe/' + member
    with zipfile.ZipFile(original) as src, zipfile.ZipFile(output, 'w', compression=codec, compresslevel=0 if defect == 'trailing-stream' else None) as dst:
        for info in src.infolist():
            value = src.read(info)
            if info.filename == name:
                prefix = value
                if defect in ('hidden-output', 'hidden-output-both'):
                    value += b'X' * (4 * 1024 * 1024)
                dst.writestr(info.filename, value)
            else:
                dst.writestr(info.filename, value)
    if defect is not None:
        with zipfile.ZipFile(output) as archive:
            central = archive.start_dir
            info = archive.getinfo(name)
        with output.open('r+b') as stream:
            stream.seek(central)
            while True:
                offset = stream.tell()
                header = stream.read(46)
                assert header[:4] == b'PK\x01\x02'
                sizes = struct.unpack_from('<HHH', header, 28)
                entry_name = stream.read(sizes[0]).decode('utf-8')
                if entry_name == name:
                    break
                stream.seek(sizes[1] + sizes[2], 1)
            if defect in ('hidden-output', 'hidden-output-both'):
                # A CRC-valid declared prefix; the physical entry contains
                # more data. Even matching forged headers must not hide it.
                for base in [offset + 16] + ([info.header_offset + 14] if defect.endswith('both') else []):
                    stream.seek(base)
                    stream.write(struct.pack('<III', zlib.crc32(prefix), info.compress_size, len(prefix)))
            elif defect == 'truncated-stream':
                for base in (offset + 20, info.header_offset + 18):
                    stream.seek(base)
                    stream.write(struct.pack('<I', info.compress_size - 1))
            elif defect == 'trailing-stream':
                stream.seek(info.header_offset + 26)
                name_len, extra_len = struct.unpack('<HH', stream.read(4))
                stream.seek(info.header_offset + 30 + name_len + extra_len)
                encoder = zlib.compressobj(9, zlib.DEFLATED, -15)
                shorter = encoder.compress(prefix) + encoder.flush()
                assert len(shorter) < info.compress_size
                stream.write(shorter + bytes(info.compress_size - len(shorter)))
            else:
                raise AssertionError(defect)
    return output


@pytest.mark.parametrize('codec', [zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED, zipfile.ZIP_BZIP2, zipfile.ZIP_LZMA])
@pytest.mark.parametrize('member', ['app.py', bundle.MANIFEST])
def test_hidden_member_bytes_rejected(candidate, tmp_path, codec, member):
    archive = _repack(tmp_path, codec, 'hidden-output', member)
    dest = tmp_path / 'checked'
    with pytest.raises(ValueError, match='member'):
        bundle.extract(archive, dest)
    assert not dest.exists()
    assert (candidate / 'app.py').read_text() == 'fixture\n'


@pytest.mark.parametrize('codec', [zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED, zipfile.ZIP_BZIP2, zipfile.ZIP_LZMA])
def test_valid_repacked_bundle_preserved(candidate, tmp_path, codec):
    archive = _repack(tmp_path, codec)
    dest = tmp_path / 'checked'
    bundle.extract(archive, dest)
    assert bundle.verify(dest)
    assert (dest / 'app.py').read_text() == 'fixture\n'
    assert (dest / bundle.MANIFEST).read_bytes() == (candidate / bundle.MANIFEST).read_bytes()


@pytest.mark.parametrize('defect', ['hidden-output-both', 'truncated-stream', 'trailing-stream'])
def test_deflate_stream_must_end_at_declared_boundary(candidate, tmp_path, defect):
    archive = _repack(tmp_path, zipfile.ZIP_DEFLATED, defect)
    dest = tmp_path / 'checked'
    with pytest.raises(ValueError, match='member'):
        bundle.extract(archive, dest)
    assert not dest.exists()


def test_forged_manifest_expansion_is_bounded(candidate, tmp_path):
    archive = _repack(tmp_path, zipfile.ZIP_DEFLATED, 'hidden-output-both', bundle.MANIFEST)
    dest = tmp_path / 'checked'
    tracemalloc.start()
    try:
        with pytest.raises(ValueError, match='member'):
            bundle.extract(archive, dest)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert peak < 2 * 1024 * 1024  # reject without expanding the hidden 4 MiB
    assert not dest.exists()


@pytest.mark.parametrize('codec', [zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED])
def test_valid_zip64_streaming_descriptor(candidate, tmp_path, codec):
    class Unseekable(io.BytesIO):
        def seek(self, *args):
            raise OSError('streaming destination')
        def tell(self):
            raise OSError('streaming destination')

    raw = Unseekable()
    with zipfile.ZipFile(tmp_path / 'bundle.zip') as src, zipfile.ZipFile(raw, 'w', compression=codec) as dst:
        for info in src.infolist():
            with dst.open(info.filename, 'w', force_zip64=True) as member:
                member.write(src.read(info))
    archive = tmp_path / 'streamed.zip'
    archive.write_bytes(raw.getvalue())
    with zipfile.ZipFile(archive) as check:
        assert all(info.flag_bits & 8 for info in check.infolist())
    dest = tmp_path / 'checked'
    bundle.extract(archive, dest)
    assert bundle.verify(dest)
    assert (dest / 'app.py').read_text() == 'fixture\n'


def test_checked_bundle_extract_install_import(candidate, tmp_path):
    # The complete checked extraction -> install -> executable import path,
    # including the ZIP64 wheel header produced by the real bundle builder.
    dest = tmp_path / 'installed'
    with (tmp_path / 'bundle.zip').open('rb') as stream:
        bundle.extract(stream, dest)
        assert not stream.closed
    python = bundle.install(dest)
    assert subprocess.check_output([str(python), '-c', 'import bundle_probe; print(bundle_probe.VALUE)']).strip() == b'42'
    assert (candidate / 'app.py').read_text() == 'fixture\n'
