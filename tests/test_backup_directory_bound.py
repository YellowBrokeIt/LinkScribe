"""Reject oversized ZIP directories before allocating member objects."""
import io
import struct
import zipfile

import pytest
import library_backup as backup


def _archive(count=2, *, forged=False, large_metadata=False, zip64=False):
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w') as archive:
        archive.comment = b'archive comment' * 100
        for i in range(count):
            name = ('manifest.json', 'transcripts.json')[i] if i < 2 else str(i)
            info = zipfile.ZipInfo(name)
            if large_metadata:
                info.comment = b'x' * 65535
                info.extra = struct.pack('<HH', 0xCAFE, 65531) + b'x' * 65531
            with archive.open(info, 'w', force_zip64=zip64) as member:
                member.write(b'{}')
    if forged:
        data = bytearray(out.getvalue())
        offset = data.rfind(b'PK\x05\x06')
        struct.pack_into('<HH', data, offset + 8, 2, 2)
        return bytes(data)
    return out.getvalue()


@pytest.mark.parametrize('count,forged', [(3, False), (20000, False), (20000, True)])
def test_directory_rejected_before_zipfile(monkeypatch, count, forged):
    data = _archive(count, forged=forged)
    def forbidden(*args, **kwargs):
        pytest.fail('ZIP entries allocated before directory bound')
    monkeypatch.setattr(backup.zipfile, 'ZipFile', forbidden)
    with pytest.raises(backup.BackupError, match='only manifest.json and transcripts.json'):
        backup.restore_backup_file(io.BytesIO(data))


@pytest.mark.parametrize('large_metadata,zip64', [(False, False), (True, False), (False, True)])
def test_two_entries_reach_existing_parser(monkeypatch, large_metadata, zip64):
    data = _archive(large_metadata=large_metadata, zip64=zip64)
    original = zipfile.ZipFile
    class ReachedParser(Exception):
        pass
    def checked(*args, **kwargs):
        with original(*args, **kwargs) as archive:
            assert set(archive.namelist()) == {'manifest.json', 'transcripts.json'}
            assert archive.testzip() is None
        raise ReachedParser
    monkeypatch.setattr(backup.zipfile, 'ZipFile', checked)
    with pytest.raises(ReachedParser):
        backup.restore_backup_file(io.BytesIO(data))


def test_small_forged_count_still_rejected():
    # The existing member-set check remains necessary after the preflight.
    with pytest.raises(backup.BackupError, match='only manifest.json and transcripts.json'):
        backup.restore_backup_file(io.BytesIO(_archive(3, forged=True)))


def test_invalid_trailer_is_classified():
    with pytest.raises(backup.BackupError, match='Invalid or damaged'):
        backup.restore_backup_file(io.BytesIO(b'not a zip'))
