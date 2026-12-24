"""Streaming ZIP descriptors must agree with the central directory."""
import io
import struct
import zipfile

import pytest

from library_backup import BackupError, _read_bounded_zip_member


class NonSeekable(io.BytesIO):
    def seek(self, *args):
        raise io.UnsupportedOperation("seek")


PAYLOAD = ("English and Ελληνικά\n" * 4000).encode()
CODECS = [zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED]


def make_archive(codec, zip64, payload=PAYLOAD):
    stream = NonSeekable()
    with zipfile.ZipFile(stream, "w", compression=codec) as archive:
        for name, data in [("manifest.json", b"{}"), ("transcripts.json", payload)]:
            with archive.open(name, "w", force_zip64=zip64) as member:
                member.write(data)
    return stream.getvalue()


def descriptor_offset(raw, name):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        info = archive.getinfo(name)
        name_len, extra_len = struct.unpack_from("<HH", raw, info.header_offset + 26)
        return info.header_offset + 30 + name_len + extra_len + info.compress_size


def read_member(raw, name):
    with io.BytesIO(raw) as stream, zipfile.ZipFile(stream) as archive:
        return _read_bounded_zip_member(archive, archive.getinfo(name), stream)


def remove_last_descriptor_bytes(raw, start, count):
    # The last member has no later local header offsets to repair. Move the
    # central directory and update its EOCD offset, preserving its contents.
    assert raw[-22:-18] == b"PK\x05\x06"
    central, = struct.unpack_from("<I", raw, len(raw) - 6)
    assert start + count <= central
    result = bytearray(raw[:start] + raw[start + count:])
    struct.pack_into("<I", result, len(result) - 6, central - count)
    return result


@pytest.mark.parametrize("codec", CODECS)
@pytest.mark.parametrize("zip64", [False, True])
@pytest.mark.parametrize("payload", [PAYLOAD, b""])
def test_signed_and_unsigned_descriptor(codec, zip64, payload):
    raw = make_archive(codec, zip64, payload)
    assert read_member(raw, "manifest.json") == b"{}"
    assert read_member(raw, "transcripts.json") == payload
    offset = descriptor_offset(raw, "transcripts.json")
    assert raw[offset:offset + 4] == b"PK\x07\x08"
    unsigned = remove_last_descriptor_bytes(raw, offset, 4)
    assert read_member(unsigned, "transcripts.json") == payload


@pytest.mark.parametrize("codec", CODECS)
@pytest.mark.parametrize("zip64", [False, True])
@pytest.mark.parametrize("name", ["manifest.json", "transcripts.json"])
@pytest.mark.parametrize("field", ["crc", "compressed", "expanded"])
def test_corrupt_descriptor(codec, zip64, name, field):
    raw = bytearray(make_archive(codec, zip64))
    offset = descriptor_offset(raw, name)
    assert raw[offset:offset + 4] == b"PK\x07\x08"
    field_offset = {"crc": 4, "compressed": 8, "expanded": 16 if zip64 else 12}[field]
    raw[offset + field_offset] ^= 1
    with pytest.raises(BackupError, match="data descriptor disagrees"):
        read_member(raw, name)


@pytest.mark.parametrize("codec", CODECS)
@pytest.mark.parametrize("zip64", [False, True])
@pytest.mark.parametrize("remove_all", [False, True])
def test_missing_or_truncated_descriptor(codec, zip64, remove_all):
    raw = make_archive(codec, zip64)
    offset = descriptor_offset(raw, "transcripts.json")
    length = 24 if zip64 else 16
    damaged = remove_last_descriptor_bytes(raw, offset if remove_all else offset + length - 1,
                                           length if remove_all else 1)
    with pytest.raises(BackupError, match="data descriptor disagrees"):
        read_member(damaged, "transcripts.json")
