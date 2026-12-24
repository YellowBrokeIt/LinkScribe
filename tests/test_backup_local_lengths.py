"""Validate local member lengths and CRC without breaking ZIP64 or descriptors."""
import io
import struct
import zipfile

import pytest

from library_backup import BackupError, _read_bounded_zip_member


class NonSeekable(io.BytesIO):
    def seek(self, *args):
        raise io.UnsupportedOperation("seek")


def make_archive(codec, descriptor=False, zip64=False):
    stream = NonSeekable() if descriptor else io.BytesIO()
    payload = ("English and Ελληνικά\n" * 4000).encode()
    with zipfile.ZipFile(stream, "w", compression=codec) as archive:
        for name, data in [("manifest.json", b"{}"), ("transcripts.json", payload)]:
            with archive.open(name, "w", force_zip64=zip64) as member:
                member.write(data)
    return stream.getvalue(), payload


def read_member(raw, name):
    with io.BytesIO(raw) as stream, zipfile.ZipFile(stream) as archive:
        return _read_bounded_zip_member(archive, archive.getinfo(name), stream)


@pytest.mark.parametrize("codec", [zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED])
@pytest.mark.parametrize("descriptor", [False, True])
@pytest.mark.parametrize("zip64", [False, True])
def test_valid_archive(codec, descriptor, zip64):
    raw, payload = make_archive(codec, descriptor, zip64)
    assert read_member(raw, "manifest.json") == b"{}"
    assert read_member(raw, "transcripts.json") == payload


@pytest.mark.parametrize("codec", [zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED])
@pytest.mark.parametrize("name", ["manifest.json", "transcripts.json"])
@pytest.mark.parametrize("field", [14, 18, 22])
def test_reject_inconsistent_local_values(codec, name, field):
    raw, _ = make_archive(codec)
    damaged = bytearray(raw)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        offset = archive.getinfo(name).header_offset + field
    old, = struct.unpack_from("<I", damaged, offset)
    struct.pack_into("<I", damaged, offset, old ^ 1)
    with pytest.raises(BackupError, match="local and central member checksums or lengths disagree"):
        read_member(damaged, name)


@pytest.mark.parametrize("codec", [zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED])
@pytest.mark.parametrize("name", ["manifest.json", "transcripts.json"])
@pytest.mark.parametrize("field", [4, 12])
def test_reject_inconsistent_local_zip64_values(codec, name, field):
    raw, _ = make_archive(codec, zip64=True)
    damaged = bytearray(raw)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        offset = archive.getinfo(name).header_offset
    name_size, = struct.unpack_from("<H", damaged, offset + 26)
    offset += 30 + name_size + field
    old, = struct.unpack_from("<Q", damaged, offset)
    struct.pack_into("<Q", damaged, offset, old ^ 1)
    with pytest.raises(BackupError, match="local and central member checksums or lengths disagree"):
        read_member(damaged, name)
