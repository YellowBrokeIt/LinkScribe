"""Versioned, validated, non-destructive transcript backup/restore.

Backups contain JSON only (no executable database, media or credentials). They
can be restored into an existing local library without overwriting edits.
"""
from __future__ import annotations

import hashlib
import io
import json
import math
import re
import sqlite3
import struct
import tempfile
import zipfile
import zlib
from typing import Any, BinaryIO

import library
from source_highlights import validate_highlights

FORMAT = "linkscr-transcript-library"
VERSION = 2
SUPPORTED_VERSIONS = {1, 2}
MAX_ARCHIVE_BYTES = 50 * 1024 * 1024
MAX_JSON_BYTES = 100 * 1024 * 1024
MAX_RECORDS = 200000
HEX_ID = re.compile(r"[a-f0-9]{32}\Z")


class BackupError(ValueError):
    """Validation error suitable for an HTTP 400 response."""


class BackupInconsistent(BackupError):
    """Stored data conflicts with safe backup creation or restoration."""


class BackupTooLarge(BackupError):
    """Compressed archive exceeds the supported upload size."""


def _encode(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")


def _finite_number(value: Any) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def _text(value: Any, limit: int) -> bool:
    if not isinstance(value, str) or len(value) > limit:
        return False
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _strict_json_decoder() -> json.JSONDecoder:
    def reject_constant(_value: str) -> Any:
        raise BackupError("Backup JSON contains a non-finite number.")

    def finite_float(value: str) -> float:
        number = float(value)
        if not math.isfinite(number):
            reject_constant(value)
        return number

    def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result = {}
        for key, value in pairs:
            if key in result:
                raise BackupError("Backup JSON contains duplicate object keys.")
            result[key] = value
        return result

    # Reject non-finite numbers and duplicate keys at every decoded level.
    return json.JSONDecoder(parse_constant=reject_constant, parse_float=finite_float,
                            object_pairs_hook=unique_object)


def _load_json(payload: bytes | str) -> Any:
    try:
        if isinstance(payload, bytes):
            payload = payload.decode(json.detect_encoding(payload), "surrogatepass")
        return _strict_json_decoder().decode(payload)
    except BackupError:
        raise
    except (UnicodeDecodeError, ValueError, RecursionError) as exc:
        raise BackupError("Backup contains invalid JSON.") from exc


def _json_text(value: Any) -> str:
    try:
        return _encode(value).decode("utf-8")
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise BackupError("Backup contains invalid JSON values.") from exc


def _validate_segments(segments: Any) -> None:
    if not isinstance(segments, list) or not 1 <= len(segments) <= 30000:
        raise BackupError("Backup contains invalid transcript segments.")
    for segment in segments:
        if not isinstance(segment, dict):
            raise BackupError("Backup contains an invalid segment.")
        start, end, text = segment.get("start"), segment.get("end"), segment.get("text")
        if (not _finite_number(start) or not _finite_number(end) or
                start < 0 or end < start or end > 7 * 24 * 3600 or not _text(text, 25000)):
            raise BackupError("Backup contains invalid segment timestamps or text.")
        if "speaker" in segment and not _text(segment["speaker"], 120):
            raise BackupError("Backup contains an invalid speaker label.")


def _validate_summary(summary: Any) -> None:
    if summary is None or summary == {}:
        return
    if (not isinstance(summary, dict) or not _text(summary.get("summary"), 12000) or
            not isinstance(summary.get("key_points"), list) or len(summary["key_points"]) > 30 or
            any(not _text(point, 900) for point in summary["key_points"]) or
            not isinstance(summary.get("chapters"), list) or len(summary["chapters"]) > 100):
        raise BackupError("Backup contains an invalid summary.")
    previous_start = -1
    for chapter in summary["chapters"]:
        if (not isinstance(chapter, dict) or not _finite_number(chapter.get("start")) or
                not 0 <= chapter["start"] <= 7 * 24 * 3600 or not _text(chapter.get("title"), 120)):
            raise BackupError("Backup contains an invalid summary chapter.")
        # Membership in the source timeline is not enough: chapter navigation
        # must also move forward. Keep equal starts for legacy compatibility.
        if chapter["start"] < previous_start:
            raise BackupError("Backup summary chapter timestamps are not in chronological order.")
        previous_start = chapter["start"]


def _validate_timed_enhancements(segments: Any, translations: Any, summary: Any) -> None:
    """Enforce the timestamp contract of both legacy and current generators.

    This is structural only: it cannot establish translation or summary meaning.
    Legacy speaker labels are retained unchanged, including translated labels.
    """
    _validate_segments(segments)
    # Match source admission and highlights: equal starts and overlapping
    # intervals are valid, but backwards starts cannot be silently reordered.
    previous_start = -1
    for segment in segments:
        start = segment["start"]
        if start < previous_start:
            raise BackupError("Backup source timestamps are not in chronological order.")
        previous_start = start
    if not isinstance(translations, dict):
        raise BackupError("Backup contains invalid enhancements.")
    for lang, items in translations.items():
        if lang not in {"en", "el"}:
            raise BackupError("Backup contains invalid translations.")
        _validate_segments(items)
        if len(items) != len(segments) or any(
            (item["start"], item["end"]) != (source["start"], source["end"])
            for source, item in zip(segments, items)
        ):
            raise BackupError("Backup translation timestamps or segment count do not match the source transcript.")
    _validate_summary(summary)
    if summary:
        starts = {segment["start"] for segment in segments}
        if any(chapter["start"] not in starts for chapter in summary["chapters"]):
            raise BackupError("Backup summary chapter timestamp does not match a source segment start.")


def _read_backup_row(row: Any) -> dict[str, Any]:
    """Decode the stored row without the interactive library's lossy repair view."""
    record = dict(row)
    for key in ("segments", "translations", "summary", "processing_metadata", "highlights"):
        raw = record[key]
        if raw is None and key in {"summary", "highlights"}:
            continue
        if not isinstance(raw, (str, bytes)):
            raise BackupError("Backup contains invalid stored JSON.")
        record[key] = _load_json(raw)
    if not isinstance(record["processing_metadata"], dict):
        raise BackupError("Processing metadata must be an object.")
    return record


def _decode_backup_text(raw: bytes) -> str:
    # SQLite's default decoder raises OperationalError while fetching a row,
    # before the per-record validation can report a damaged library. Keep
    # strict decoding, but classify only this specific failure as a conflict.
    try:
        return raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise BackupInconsistent(
            "A saved transcript has inconsistent backup data: invalid stored Unicode text. "
            "No records were changed. Use the local SQLite backup procedure to preserve the library."
        ) from exc


class _CheckedBackupWriter:
    """Reject short writes and cap the caller-owned ZIP destination."""

    def __init__(self, stream: BinaryIO):
        self._stream = stream

    def write(self, data: bytes) -> int:
        # ZIP writers seek backwards to patch local headers. Bound the end
        # offset of each write, not the cumulative bytes written.
        if self._stream.tell() + len(data) > MAX_ARCHIVE_BYTES:
            raise BackupError("Library backup exceeds the 50 MB restore limit; use the local SQLite backup procedure.")
        written = self._stream.write(data)
        if written != len(data):
            raise OSError("Incomplete backup write")
        return written

    def __getattr__(self, name):
        return getattr(self._stream, name)


def write_backup(stream: BinaryIO) -> int:
    """Write a snapshot to an empty seekable stream owned by the caller."""
    digest = hashlib.sha256()
    size = count = 0
    conn = library._connect()
    try:
        conn.text_factory = _decode_backup_text
        conn.execute("BEGIN")
        with zipfile.ZipFile(_CheckedBackupWriter(stream), "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zipout:
            with zipout.open("transcripts.json", "w") as member:
                def write(chunk: bytes) -> None:
                    nonlocal size
                    size += len(chunk)
                    if size > MAX_JSON_BYTES:
                        raise BackupError("Library is too large for a browser backup; use the local SQLite backup procedure.")
                    digest.update(chunk)
                    member.write(chunk)

                write(_encode({"format": FORMAT, "version": VERSION, "records": []})[:-2])
                for row in conn.execute("SELECT * FROM transcripts ORDER BY id"):
                    if count >= MAX_RECORDS:
                        raise BackupError("Library has too many records for a browser backup; use the local SQLite backup procedure.")
                    if count:
                        write(b",")
                    try:
                        record = _read_backup_row(row)
                        _validate_record(record)
                        try:
                            encoded = _encode(record)
                        except (ValueError, UnicodeError, RecursionError, TypeError) as exc:
                            raise BackupError("Backup contains invalid JSON values.") from exc
                    except BackupError as exc:
                        raise BackupInconsistent(
                            f"A saved transcript has inconsistent backup data: {exc} "
                            "No records were changed. Use the local SQLite backup procedure to preserve the library."
                        ) from exc
                    write(encoded)
                    count += 1
                write(b"]}")
            meta = {"format": FORMAT, "version": VERSION, "records": count,
                    "sha256": digest.hexdigest()}
            zipout.writestr("manifest.json", _encode(meta))
        conn.rollback()
    finally:
        conn.close()
    if stream.tell() > MAX_ARCHIVE_BYTES:
        raise BackupError("Library backup exceeds the 50 MB restore limit; use the local SQLite backup procedure.")
    return count


def make_backup() -> tuple[bytes, int]:
    """Compatibility helper for callers explicitly requiring archive bytes."""
    with io.BytesIO() as stream:
        count = write_backup(stream)
        return stream.getvalue(), count


def _validate_record(record: Any) -> str:
    if not isinstance(record, dict):
        raise BackupError("Backup record is not an object.")
    identifier = record.get("id")
    if not isinstance(identifier, str) or not HEX_ID.fullmatch(identifier):
        raise BackupError("Backup contains an invalid transcript ID.")
    source = record.get("source")
    title = record.get("title")
    language = record.get("language")
    method = record.get("method")
    if (not _text(source, 4096) or not _text(title, 500) or not title or
            not _text(language, 32) or not _text(method, 100)):
        raise BackupError("Backup record metadata is invalid.")
    segments = record.get("segments")
    translations = record.get("translations", {})
    summary = record.get("summary")
    _validate_timed_enhancements(segments, translations, summary)
    highlights = record.get("highlights")
    if highlights is not None:
        try:
            validate_highlights(highlights, segments)
        except ValueError as exc:
            raise BackupError("Backup source highlights do not match their transcript.") from exc
    try:
        processing_metadata = library._processing_metadata_json(record.get("processing_metadata", {}))
    except ValueError as exc:
        raise BackupError(str(exc)) from exc
    created_at = record.get("created_at")
    updated_at = record.get("updated_at")
    if any(not _finite_number(v) or v < 0 for v in (created_at, updated_at)):
        raise BackupError("Backup contains an invalid timestamp.")
    return processing_metadata


def _validated_record(record: Any) -> tuple:
    processing_metadata = _validate_record(record)
    segments = record["segments"]
    summary = record.get("summary")
    highlights = record.get("highlights")
    return (record["id"], record["source"], record["title"], record["language"], record["method"],
            _json_text(segments), library._plain(segments),
            _json_text(record.get("translations", {})),
            _json_text(summary) if summary is not None else None,
            processing_metadata,
            _json_text(highlights) if highlights is not None else None,
            float(record["created_at"]), float(record["updated_at"]))


def restore_backup(archive_bytes: bytes) -> dict[str, int]:
    """Validate *all* rows before inserting. Skip existing IDs; never overwrite."""
    if not archive_bytes or len(archive_bytes) > MAX_ARCHIVE_BYTES:
        raise BackupError("Backup ZIP must be 50 MB or smaller.")
    return restore_backup_file(io.BytesIO(archive_bytes))


def _read_bounded_zip_member(archive: zipfile.ZipFile, info: zipfile.ZipInfo,
                             archive_file: BinaryIO) -> bytes:
    """Read exactly one complete, bounded ZIP member and verify its CRC."""
    # Let the standard reader validate the local name, flags it supports,
    # and member overlap before accessing the raw compressed byte range.
    # Check header agreement for both supported compression methods.
    with archive.open(info):
        pass
    archive_file.seek(info.header_offset)
    header = archive_file.read(30)
    if len(header) != 30 or header[:4] != b"PK\x03\x04":
        raise BackupError("Invalid backup ZIP member header.")
    flags, codec = struct.unpack_from("<HH", header, 6)
    if flags != info.flag_bits or codec != info.compress_type:
        raise BackupError("Backup ZIP local and central member headers disagree.")

    # With no data descriptor, the local header must carry the actual CRC
    # and lengths. ZIP64 stores overflowing 32-bit lengths in a local extra
    # field; forced ZIP64 is also valid for small ordinary backup members.
    if not flags & 8:
        local_crc, compressed, expanded = struct.unpack_from("<III", header, 14)
        if compressed == 0xFFFFFFFF or expanded == 0xFFFFFFFF:
            name_size, extra_size = struct.unpack_from("<HH", header, 26)
            archive_file.seek(name_size, io.SEEK_CUR)
            extra = archive_file.read(extra_size)
            position = 0
            while position + 4 <= len(extra):
                tag, length = struct.unpack_from("<HH", extra, position)
                position += 4
                field = extra[position:position + length]
                if len(field) != length:
                    break
                if tag == 1:
                    needed = 8 * ((expanded == 0xFFFFFFFF) + (compressed == 0xFFFFFFFF))
                    if len(field) < needed:
                        break
                    offset = 0
                    if expanded == 0xFFFFFFFF:
                        expanded, = struct.unpack_from("<Q", field, offset)
                        offset += 8
                    if compressed == 0xFFFFFFFF:
                        compressed, = struct.unpack_from("<Q", field, offset)
                    break
                position += length
            # The normal decoder below expects to start just after the fixed header.
            archive_file.seek(info.header_offset + 30)
        if (local_crc, compressed, expanded) != (info.CRC, info.compress_size, info.file_size):
            raise BackupError("Backup ZIP local and central member checksums or lengths disagree.")

    else:
        # Streaming ZIP writers place the CRC and sizes after the compressed
        # bytes. Validate that record too, without reading into the following
        # member or central directory. Its signature is optional.
        name_size, extra_size = struct.unpack_from("<HH", header, 26)
        descriptor_offset = info.header_offset + 30 + name_size + extra_size + info.compress_size
        boundary = min((entry.header_offset for entry in archive.infolist()
                        if entry.header_offset > info.header_offset),
                       default=archive.start_dir)
        boundary = min(boundary, archive.start_dir)
        compressed, expanded = struct.unpack_from("<II", header, 18)
        zip64 = (compressed == 0xFFFFFFFF or expanded == 0xFFFFFFFF
                 or info.compress_size >= 0xFFFFFFFF or info.file_size >= 0xFFFFFFFF)
        expected = struct.pack("<IQQ" if zip64 else "<III",
                               info.CRC, info.compress_size, info.file_size)
        archive_file.seek(descriptor_offset)
        descriptor = archive_file.read(max(0, min(len(expected) + 4, boundary - descriptor_offset)))
        if not (descriptor.startswith(expected)
                or descriptor.startswith(b"PK\x07\x08" + expected)):
            raise BackupError("Backup ZIP data descriptor disagrees with the central directory.")
        archive_file.seek(info.header_offset + 30)

    if info.compress_type == zipfile.ZIP_STORED:
        if info.compress_size != info.file_size:
            raise BackupError("Stored ZIP member lengths do not match.")
        with archive.open(info) as member:
            data = member.read(info.file_size + 1)
        if len(data) != info.file_size or zlib.crc32(data) != info.CRC:
            raise BackupError("Backup ZIP member length or checksum does not match.")
        return data

    # ZipExtFile can return a CRC-valid prefix even when DEFLATE never reached
    # its end marker, or silently ignore bytes after the end marker.
    name_size, extra_size = struct.unpack_from("<HH", header, 26)
    archive_file.seek(name_size + extra_size, io.SEEK_CUR)

    decoder = zlib.decompressobj(-zlib.MAX_WBITS)
    remaining = info.compress_size
    chunk = b""
    size = crc = 0
    with io.BytesIO() as output:
        while not decoder.eof:
            if not chunk and remaining:
                chunk = archive_file.read(min(65536, remaining))
                if not chunk:
                    raise BackupError("Truncated backup ZIP member.")
                remaining -= len(chunk)
            # Bound each expansion and retain one byte of headroom to detect
            # underclaimed sizes without expanding attacker-controlled tails.
            data = decoder.decompress(chunk, min(65536, info.file_size - size + 1))
            chunk = decoder.unconsumed_tail
            size += len(data)
            if size > info.file_size:
                raise BackupError("Backup ZIP member length does not match its declared size.")
            output.write(data)
            crc = zlib.crc32(data, crc)
            if not decoder.eof and not chunk and not remaining and not data:
                raise BackupError("Incomplete DEFLATE stream in backup ZIP member.")
        if remaining or decoder.unused_data or chunk:
            raise BackupError("Trailing compressed data in backup ZIP member.")
        if size != info.file_size or crc != info.CRC:
            raise BackupError("Backup ZIP member length or checksum does not match.")
        return output.getvalue()


_JSON_WHITESPACE = re.compile(r"[ \t\r\n]*")


def _stage_restore_records(text: str, manifest: dict, staging: BinaryIO) -> tuple[int, str]:
    """Validate one record at a time into a private, disposable SQL-parameter spool.

    Use the standard strict decoder for each value; handle only the document's
    outer object and records array here. This avoids a full decoded object tree
    and a second in-memory list of serialized SQL rows. The caller checks the
    ZIP length, CRC and SHA-256 first. No library connection is opened here.
    """
    decoder = _strict_json_decoder()
    position = count = 0
    fields: dict[str, Any] = {}
    seen: set[str] = set()
    ids: set[str] = set()
    digest = hashlib.sha256()

    def peek() -> str:
        nonlocal position
        position = _JSON_WHITESPACE.match(text, position).end()
        return text[position:position + 1]

    def consume(character: str) -> None:
        nonlocal position
        if peek() != character:
            raise BackupError("Backup contains invalid JSON.")
        position += 1

    def value() -> Any:
        nonlocal position
        peek()
        item, position = decoder.raw_decode(text, position)
        return item

    try:
        consume("{")
        if peek() != "}":
            while True:
                if peek() != '"':
                    raise BackupError("Backup contains invalid JSON.")
                key = value()
                if key in seen:
                    raise BackupError("Backup JSON contains duplicate object keys.")
                seen.add(key)
                consume(":")
                if key == "records":
                    consume("[")
                    if peek() != "]":
                        while True:
                            if count >= MAX_RECORDS:
                                raise BackupError("Backup contains too many records.")
                            # The admitted manifest already fixes the exact count.
                            # Do not decode or stage records beyond that count.
                            if count >= manifest["records"]:
                                raise BackupError("Backup manifest does not match its records.")
                            record = value()
                            if (manifest["version"] == 1 and isinstance(record, dict)
                                    and record.get("highlights") is not None):
                                raise BackupError("Source highlights require a version 2 backup.")
                            row = _validated_record(record)
                            if row[0] in ids:
                                raise BackupError("Backup contains duplicate transcript IDs.")
                            ids.add(row[0])
                            encoded = _encode(row) + b"\n"
                            if staging.write(encoded) != len(encoded):
                                raise OSError("Incomplete temporary backup write.")
                            digest.update(encoded)
                            count += 1
                            del record, row
                            if peek() != ",":
                                break
                            consume(",")
                    consume("]")
                else:
                    # Unknown fields remain syntactically and numerically
                    # validated, but do not become retained objects.
                    item = value()
                    if key in {"format", "version"}:
                        fields[key] = item
                    del item
                if peek() != ",":
                    break
                consume(",")
        consume("}")
        if peek():
            raise BackupError("Backup contains invalid JSON.")
    except BackupError:
        raise
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise BackupError("Backup contains invalid JSON.") from exc
    if (fields.get("format") != FORMAT or type(fields.get("version")) is not int
            or fields["version"] != manifest["version"] or "records" not in seen
            or count != manifest["records"]):
        raise BackupError("Backup manifest does not match its records.")
    return count, digest.hexdigest()


def _staged_rows(staging: BinaryIO, count: int, expected_digest: str):
    """Verify the complete spool inside the single insertion transaction."""
    digest = hashlib.sha256()
    try:
        for _ in range(count):
            line = staging.readline()
            if not line.endswith(b"\n"):
                raise ValueError("Incomplete staged row.")
            digest.update(line)
            row = json.loads(line)
            # A damaged spool may still contain syntactically valid JSON.
            # Check its binding shape before passing it to SQLite, where a
            # malformed value could raise an unrelated, unhandled exception.
            if not isinstance(row, list) or len(row) != 13:
                raise ValueError("Invalid staged row shape.")
            for index, value in enumerate(row[:11]):
                if value is None and index in {8, 10}:
                    continue
                if not isinstance(value, str):
                    raise ValueError("Invalid staged text binding.")
                value.encode("utf-8")
            if any(type(value) is not float or not math.isfinite(value) for value in row[11:]):
                raise ValueError("Invalid staged timestamp binding.")
            yield row
        if staging.read(1) or digest.hexdigest() != expected_digest:
            raise ValueError("Staged backup content changed.")
    except (OSError, ValueError, UnicodeError, RecursionError) as exc:
        raise BackupError("Could not read validated temporary backup data. No records were changed.") from exc


def _check_backup_directory(archive_file):
    """Bound central-directory parsing before ZipFile allocates entry objects."""
    # Use the same CPython trailer reader as ZipFile, including ZIP64 and
    # archive comments. Two entries can each have at most three 16-bit
    # variable-length fields (filename, extra data, comment).
    end = zipfile._EndRecData(archive_file)
    if end is None:
        raise zipfile.BadZipFile("Missing ZIP central directory")
    if (end[zipfile._ECD_ENTRIES_TOTAL] != 2 or
            end[zipfile._ECD_SIZE] > 2 * (46 + 3 * 65535)):
        raise BackupError("Backup ZIP must contain only manifest.json and transcripts.json.")
    archive_file.seek(0)


def restore_backup_file(archive_file: BinaryIO) -> dict[str, int]:
    """Restore a seekable binary archive without copying or closing the input."""
    try:
        size = archive_file.seek(0, io.SEEK_END)
        if size > MAX_ARCHIVE_BYTES:
            raise BackupTooLarge("Backup ZIP must be 50 MB or smaller.")
        if not size:
            raise BackupError("Backup ZIP must be 50 MB or smaller.")
        _check_backup_directory(archive_file)
        with zipfile.ZipFile(archive_file) as archive:
            files = archive.infolist()
            if (len(files) != 2 or {x.filename for x in files} != {"manifest.json", "transcripts.json"}
                    or any(x.is_dir() or x.flag_bits & 1 or x.orig_filename != x.filename
                           for x in files)):
                raise BackupError("Backup ZIP must contain only manifest.json and transcripts.json.")
            # Application-generated backups use DEFLATE; also accept ordinary
            # uncompressed ZIPs. Other codecs in ZipExtFile can decompress a
            # whole input chunk without respecting the requested output size.
            if any(x.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED) for x in files):
                raise BackupError("Backup ZIP must use standard DEFLATE compression or no compression.")
            manifest_info = archive.getinfo("manifest.json")
            payload_info = archive.getinfo("transcripts.json")
            if manifest_info.file_size > 8192:
                raise BackupError("Backup manifest is too large.")
            if payload_info.file_size > MAX_JSON_BYTES:
                raise BackupError("Backup transcript data exceeds 100 MB.")
            manifest = _load_json(_read_bounded_zip_member(archive, manifest_info, archive_file))
            # Reject an impossible manifest before expanding up to 100 MiB
            # of transcript data. The digest itself is still checked below.
            if (not isinstance(manifest, dict) or manifest.get("format") != FORMAT or
                    type(manifest.get("version")) is not int or manifest["version"] not in SUPPORTED_VERSIONS or
                    type(manifest.get("records")) is not int or manifest["records"] < 0 or
                    not isinstance(manifest.get("sha256"), str) or
                    not re.fullmatch(r"[a-f0-9]{64}", manifest["sha256"])):
                raise BackupError("Backup format or checksum is invalid.")
            if manifest["records"] > MAX_RECORDS:
                raise BackupError("Backup contains too many records.")
            payload = _read_bounded_zip_member(archive, payload_info, archive_file)
    except (zipfile.BadZipFile, EOFError, OSError, RuntimeError, NotImplementedError,
            UnicodeDecodeError, zlib.error) as exc:
        raise BackupError("Invalid or damaged LinkScribe backup ZIP.") from exc
    if hashlib.sha256(payload).hexdigest() != manifest["sha256"]:
        raise BackupError("Backup format or checksum is invalid.")
    try:
        text = payload.decode(json.detect_encoding(payload), "surrogatepass")
    except UnicodeError as exc:
        raise BackupError("Backup contains invalid JSON.") from exc
    del payload
    # The file contains only validated SQL parameters, never executable input.
    # TemporaryFile owns cleanup on success and all exception paths.
    try:
        staging = tempfile.TemporaryFile(mode="w+b")
    except OSError as exc:
        raise BackupError("Could not create temporary storage for backup restore. No records were changed.") from exc
    with staging:
        try:
            count, staged_digest = _stage_restore_records(text, manifest, staging)
            del text
            staging.seek(0)
        except OSError as exc:
            raise BackupError("Could not stage backup records in temporary storage. No records were changed.") from exc
        conn = library._connect()
        blocked_write = False

        def admit_restore_write(action, table, column, database, origin):
            # This transaction may insert only the explicitly staged transcript
            # rows. A local trigger (including a nested audit trigger) must
            # not update/delete existing library rows, insert extra transcripts,
            # or change the batch/standalone submission journals. Ordinary
            # read-only checks and writes to unrelated audit tables still work.
            nonlocal blocked_write
            if (action in (sqlite3.SQLITE_INSERT, sqlite3.SQLITE_UPDATE, sqlite3.SQLITE_DELETE)
                    and table is not None and table.casefold() in {
                        "transcripts", "batch_queue", "batch_queue_items", "submission_receipts",
                    } and not (action == sqlite3.SQLITE_INSERT and table.casefold() == "transcripts"
                               and database == "main" and origin is None)):
                blocked_write = True
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK

        try:
            conn.set_authorizer(admit_restore_write)
            with conn:
                # Check identity under the same write lock as insertion. A
                # skipped INSERT (e.g. RAISE(IGNORE)) is not evidence that the
                # ID already existed. Existing records never fire insert triggers.
                conn.execute("BEGIN IMMEDIATE")
                inserted_ids: set[str] = set()
                exists = "SELECT 1 FROM transcripts WHERE id=?"
                for row in _staged_rows(staging, count, staged_digest):
                    identity = (row[0],)
                    if conn.execute(exists, identity).fetchone() is not None:
                        continue
                    cursor = conn.execute("""INSERT INTO transcripts
                      (id,source,title,language,method,segments,plain_text,translations,summary,processing_metadata,highlights,created_at,updated_at)
                      VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""", row)
                    if cursor.rowcount != 1 or conn.execute(exists, identity).fetchone() is None:
                        raise BackupInconsistent("The destination library rejected a backup record. No records were changed.")
                    inserted_ids.add(row[0])
                # Verify newly restored content, not just primary-key presence.
                # A later insertion can also change an earlier row. Replay the
                # validated spool under the same transaction before committing;
                # keep only IDs in memory, never another full transcript list.
                if inserted_ids:
                    conn.text_factory = _decode_backup_text
                    try:
                        staging.seek(0)
                    except OSError as exc:
                        raise BackupError("Could not read validated temporary backup data. No records were changed.") from exc
                    readback = """SELECT id,source,title,language,method,segments,plain_text,
                        translations,summary,processing_metadata,highlights,created_at,updated_at
                        FROM transcripts WHERE id=?"""
                    for row in _staged_rows(staging, count, staged_digest):
                        if row[0] in inserted_ids:
                            actual = conn.execute(readback, (row[0],)).fetchone()
                            if actual is None or tuple(actual) != tuple(row):
                                raise BackupInconsistent("The destination library changed a backup record. No records were changed.")
                inserted = len(inserted_ids)
        except sqlite3.IntegrityError as exc:
            raise BackupInconsistent("The destination library rejected a backup record. No records were changed.") from exc
        except sqlite3.DatabaseError as exc:
            if blocked_write:
                raise BackupInconsistent("The destination library attempted to change protected records during restore. No records were changed.") from exc
            raise
        finally:
            conn.close()
    return {"total": count, "imported": inserted, "already_present": count - inserted}
