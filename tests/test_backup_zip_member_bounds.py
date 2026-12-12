"""Exercise actual ZIP decompression and SQLite restore without ASR dependencies."""
import hashlib
import io
import json
import struct
import tracemalloc
import zipfile
import zlib

import pytest

import library
import library_backup as backup


NAMES = ("manifest.json", "transcripts.json")
CODECS = (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)


def contents(version=2, identifier="a" * 32):
    row = {"id": identifier, "source": "uploaded:fixture.wav", "title": "Δοκιμή",
           "language": "el", "method": "fixture", "created_at": 10, "updated_at": 11,
           "segments": [{"start": 0, "end": 1.25, "text": "Γεια σου", "speaker": "Ομιλητής 1"}],
           "translations": {"en": [{"start": 0, "end": 1.25, "text": "Hello"}]},
           "summary": {"summary": "Greeting", "key_points": [], "chapters": [{"start": 0, "title": "Αρχή"}]}}
    payload = json.dumps({"format": backup.FORMAT, "version": version, "records": [row]}, ensure_ascii=False).encode()
    manifest = json.dumps({"format": backup.FORMAT, "version": version, "records": 1,
                           "sha256": hashlib.sha256(payload).hexdigest()}).encode()
    return dict(zip(NAMES, (manifest, payload))), row


def bundle(parts, codecs=CODECS, *, descriptor=False):
    class NonSeekable(io.BytesIO):
        def seek(self, *_args):
            raise OSError("nonseekable ZIP output")
    stream = NonSeekable() if descriptor else io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        for name, codec in zip(NAMES, codecs):
            archive.writestr(name, parts[name], compress_type=codec)
    return stream.getvalue()


def alter_size(archive, name, declared, crc):
    # Patch the central directory, not the actual compressed bytes. Python's
    # reader previously accepted a CRC that covered only the forged prefix.
    raw = bytearray(archive)
    eocd = raw.rindex(b"PK\x05\x06")
    offset = struct.unpack_from("<I", raw, eocd + 16)[0]
    for _ in NAMES:
        assert raw[offset:offset + 4] == b"PK\x01\x02"
        n, extra, comment = struct.unpack_from("<HHH", raw, offset + 28)
        if raw[offset + 46:offset + 46 + n] == name.encode():
            struct.pack_into("<I", raw, offset + 16, crc)
            struct.pack_into("<I", raw, offset + 24, declared)
            return bytes(raw)
        offset += 46 + n + extra + comment
    raise AssertionError("member missing")


@pytest.fixture
def database(monkeypatch, tmp_path):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    return tmp_path


def rows():
    conn = library._connect()
    try:
        return [dict(row) for row in conn.execute("SELECT * FROM transcripts ORDER BY id")]
    finally:
        conn.close()


@pytest.mark.parametrize("version", [1, 2])
@pytest.mark.parametrize("manifest_codec", CODECS)
@pytest.mark.parametrize("payload_codec", CODECS)
@pytest.mark.parametrize("descriptor", [False, True])
def test_valid_zip_legacy_current_and_restart(database, version, manifest_codec, payload_codec, descriptor):
    parts, row = contents(version)
    archive = bundle(parts, (manifest_codec, payload_codec), descriptor=descriptor)
    assert backup.restore_backup(archive) == {"total": 1, "imported": 1, "already_present": 0}
    saved = rows()
    assert saved[0]["title"] == row["title"]
    for key in ("segments", "translations", "summary"):
        assert json.loads(saved[0][key]) == row[key]
    exported, count = backup.make_backup()
    assert count == 1
    assert backup.restore_backup(exported)["already_present"] == 1
    assert rows() == saved
    # Reopen a separate fresh database and restore the app-generated ZIP.
    library.DB_FILE = database / "restored.sqlite3"
    assert backup.restore_backup(exported)["imported"] == 1
    assert rows() == saved


@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("codec", CODECS)
@pytest.mark.parametrize("direction", ["underclaim", "overclaim"])
def test_forged_lengths_rejected_before_database(database, monkeypatch, name, codec, direction):
    old_parts, _ = contents(identifier="f" * 32)
    backup.restore_backup(bundle(old_parts))
    before = rows()
    parts, _ = contents()
    original = parts[name]
    if direction == "underclaim":
        parts[name] += b" " * (64 * 1024)
        declared = len(original)
    else:
        declared = len(original) + 1
    archive = alter_size(bundle(parts, (codec, codec)), name, declared, zlib.crc32(original))
    with monkeypatch.context() as patch:
        patch.setattr(library, "_connect", lambda: pytest.fail("Invalid ZIP reached SQLite"))
        with pytest.raises(backup.BackupError):
            backup.restore_backup(archive)
    assert rows() == before
    good, _ = contents()
    assert backup.restore_backup(bundle(good))["imported"] == 1


@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("codec,module", [(zipfile.ZIP_BZIP2, "bz2"), (zipfile.ZIP_LZMA, "lzma")])
def test_other_codecs_rejected_before_any_member_open(database, monkeypatch, name, codec, module):
    pytest.importorskip(module)
    parts, _ = contents()
    archive = bundle(parts, tuple(codec if key == name else zipfile.ZIP_DEFLATED for key in NAMES))
    monkeypatch.setattr(zipfile.ZipFile, "open", lambda *_a, **_kw: pytest.fail("Unsafe codec reached decompression"))
    with pytest.raises(backup.BackupError, match="DEFLATE"):
        backup.restore_backup(archive)


@pytest.mark.parametrize("codec", CODECS)
def test_exact_advertised_member_bound(database, monkeypatch, codec):
    parts, _ = contents()
    parts[NAMES[0]] += b" " * (8192 - len(parts[NAMES[0]]))
    monkeypatch.setattr(backup, "MAX_JSON_BYTES", len(parts[NAMES[1]]))
    assert backup.restore_backup(bundle(parts, (codec, codec)))["imported"] == 1


def test_underclaimed_deflate_manifest_does_not_expand_eight_mib(database):
    parts, _ = contents()
    original = parts[NAMES[0]]
    parts[NAMES[0]] += b" " * (8 * 1024 * 1024)
    archive = alter_size(bundle(parts, (zipfile.ZIP_DEFLATED,) * 2), NAMES[0], len(original), zlib.crc32(original))
    tracemalloc.start()
    try:
        with pytest.raises(backup.BackupError):
            backup.restore_backup(archive)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert peak < 2 * 1024 * 1024, peak
