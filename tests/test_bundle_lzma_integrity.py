"""Exercise ZIP LZMA member admission with real compressed streams."""
import io
import struct
import zipfile
import zlib

import pytest
from distribution import linux_bundle as bundle


def compressed(value):
    raw = io.BytesIO()
    with zipfile.ZipFile(raw, 'w', compression=zipfile.ZIP_LZMA) as archive:
        archive.writestr('member', value)
    with zipfile.ZipFile(raw) as archive:
        info = archive.getinfo('member')
        n, x = struct.unpack_from('<HH', raw.getvalue(), info.header_offset + 26)
        offset = info.header_offset + 30 + n + x
        return raw.getvalue()[offset:offset + info.compress_size]


def repack(payload, admitted, flags=2):
    """One-member ZIP with agreeing local/central metadata and arbitrary payload."""
    name = b'member'
    codec = zipfile.ZIP_LZMA
    crc = zlib.crc32(admitted)
    header = struct.pack('<4s5H3I2H', b'PK\x03\x04', 63, flags, codec, 0, 0,
                         crc, len(payload), len(admitted), len(name), 0) + name
    central = struct.pack('<4s6H3I5H2I', b'PK\x01\x02', 63, 63, flags, codec, 0, 0,
                          crc, len(payload), len(admitted), len(name), 0, 0, 0, 0, 0, 0) + name
    end = struct.pack('<4s4H2IH', b'PK\x05\x06', 0, 0, 1, 1, len(central),
                      len(header) + len(payload), 0)
    return io.BytesIO(header + payload + central + end)


def read(raw):
    with zipfile.ZipFile(raw) as archive:
        info = archive.getinfo('member')
        out = io.BytesIO()
        bundle._copy_member(archive, raw, info, out, 30 + len('member'))
        return out.getvalue()


@pytest.mark.parametrize('value', [b'', b'x', b'abc' * 17000, bytes(range(256)) * 1024])
def test_valid_lzma(value):
    assert read(repack(compressed(value), value)) == value


@pytest.mark.parametrize('admitted', [b'', b'prefix'])
def test_hidden_expansion_rejected(admitted):
    payload = compressed(admitted + b'X' * (4 * 1024 * 1024))
    with pytest.raises(ValueError, match='member'):
        read(repack(payload, admitted))


@pytest.mark.parametrize('change', ['truncated', 'trailing', 'second-stream'])
def test_eos_and_compressed_boundary(change):
    value = b'prefix' * 1000
    payload = compressed(value)
    if change == 'truncated':
        payload = payload[:-1]
    elif change == 'trailing':
        payload += b'junk'
    else:
        payload += compressed(b'other')[9:]
    with pytest.raises(ValueError, match='member'):
        read(repack(payload, value))


def test_no_eos_flag_keeps_compatible_stream():
    value = b'prefix' * 1000
    # A complete output with the last byte of the EOS marker removed is a
    # useful no-marker decoder control; bit 1 explicitly makes EOS optional.
    assert read(repack(compressed(value)[:-1], value, flags=0)) == value


def test_no_eos_flag_still_rejects_hidden_output():
    value = b'prefix'
    with pytest.raises(ValueError, match='member'):
        read(repack(compressed(value + b'X' * 10000), value, flags=0))


@pytest.mark.parametrize('change', ['short', 'properties-length', 'properties-value'])
def test_invalid_properties(change):
    value = b'prefix'
    payload = bytearray(compressed(value))
    if change == 'short':
        payload = payload[:8]
    elif change == 'properties-length':
        payload[2] = 4
    else:
        payload[4] = 255
    with pytest.raises(ValueError, match='member'):
        read(repack(payload, value))


def test_dictionary_is_bounded_by_admitted_size(monkeypatch):
    import lzma
    value = b'prefix'
    payload = bytearray(compressed(value))
    struct.pack_into('<I', payload, 5, 0x7fffffff)
    original = lzma.LZMADecompressor
    requested = []

    def decoder(*args, **kwargs):
        requested.append(kwargs['filters'][0]['dict_size'])
        # Never actually allocate the forged huge dictionary in the test.
        assert requested[-1] <= 4096
        return original(*args, **kwargs)

    monkeypatch.setattr(lzma, 'LZMADecompressor', decoder)
    assert read(repack(payload, value)) == value
    assert requested == [4096]
