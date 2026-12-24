"""Both accepted ZIP codecs require consistent local and central headers."""
import io
import struct
import zipfile

import pytest

from library_backup import BackupError, _read_bounded_zip_member


class NonSeekable(io.BytesIO):
    def seek(self, *args):
        raise io.UnsupportedOperation("seek")


def make_archive(codec, descriptor=False):
    stream = NonSeekable() if descriptor else io.BytesIO()
    payload = ("English and Ελληνικά\n" * 4000).encode()
    with zipfile.ZipFile(stream, "w", compression=codec) as archive:
        archive.writestr("manifest.json", b"{}")
        archive.writestr("transcripts.json", payload)
    return stream.getvalue(), payload


def read_member(raw, name):
    with io.BytesIO(raw) as stream, zipfile.ZipFile(stream) as archive:
        return _read_bounded_zip_member(archive, archive.getinfo(name), stream)


@pytest.mark.parametrize("codec", [zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED])
@pytest.mark.parametrize("descriptor", [False, True])
def test_valid_archive(codec, descriptor):
    raw, payload = make_archive(codec, descriptor)
    assert read_member(raw, "manifest.json") == b"{}"
    assert read_member(raw, "transcripts.json") == payload


@pytest.mark.parametrize("codec", [zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED])
@pytest.mark.parametrize("name", ["manifest.json", "transcripts.json"])
@pytest.mark.parametrize("field,mask", [(6, 1), (6, 8), (6, 2048), (8, 8)])
def test_reject_inconsistent_local_header(codec, name, field, mask):
    raw, _ = make_archive(codec)
    damaged = bytearray(raw)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        offset = archive.getinfo(name).header_offset + field
    old, = struct.unpack_from("<H", damaged, offset)
    struct.pack_into("<H", damaged, offset, old ^ mask)
    with pytest.raises(BackupError, match="local and central member headers disagree"):
        read_member(damaged, name)
