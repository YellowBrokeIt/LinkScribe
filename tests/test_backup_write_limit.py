"""Exercise the backup writer's on-disk bound with real seekable ZIP streams."""
import io
import random
import tempfile
import zipfile

import pytest
import library_backup as backup


@pytest.mark.parametrize("limit", [64, 4096])
def test_exact_limit_and_header_rewrite(monkeypatch, limit):
    monkeypatch.setattr(backup, "MAX_ARCHIVE_BYTES", limit)
    with tempfile.TemporaryFile() as raw:
        writer = backup._CheckedBackupWriter(raw)
        assert writer.write(b"x" * limit) == limit
        writer.seek(0)
        assert writer.write(b"abc") == 3
        writer.seek(0, io.SEEK_END)
        assert writer.tell() == limit
        with pytest.raises(backup.BackupError, match="50 MB restore limit"):
            writer.write(b"!")
        assert raw.seek(0, io.SEEK_END) == limit


@pytest.mark.parametrize("compression", [zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED])
def test_real_zip_never_exceeds_limit(monkeypatch, compression):
    monkeypatch.setattr(backup, "MAX_ARCHIVE_BYTES", 4096)
    payload = random.Random(12).randbytes(100_000)
    with tempfile.TemporaryFile() as raw:
        with pytest.raises(backup.BackupError, match="50 MB restore limit"):
            with zipfile.ZipFile(backup._CheckedBackupWriter(raw), "w", compression=compression) as archive:
                archive.writestr("transcripts.json", payload)
        assert raw.seek(0, io.SEEK_END) <= 4096


@pytest.mark.parametrize("compression", [zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED])
def test_valid_zip_unchanged_at_exact_final_size(monkeypatch, compression):
    def make(stream):
        with zipfile.ZipFile(stream, "w", compression=compression) as archive:
            for name in ("transcripts.json", "manifest.json"):
                info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                archive.writestr(info, "Ελληνικά English".encode(), compress_type=compression)
    expected = io.BytesIO()
    make(expected)
    monkeypatch.setattr(backup, "MAX_ARCHIVE_BYTES", len(expected.getvalue()))
    actual = io.BytesIO()
    make(backup._CheckedBackupWriter(actual))
    assert actual.getvalue() == expected.getvalue()
    with zipfile.ZipFile(actual) as archive:
        assert archive.testzip() is None
        assert archive.read("transcripts.json").decode() == "Ελληνικά English"


def test_short_write_still_rejected(monkeypatch):
    monkeypatch.setattr(backup, "MAX_ARCHIVE_BYTES", 64)
    class ShortStream(io.BytesIO):
        def write(self, data):
            return super().write(data[:1])
    with pytest.raises(OSError, match="Incomplete backup write"):
        backup._CheckedBackupWriter(ShortStream()).write(b"abc")
