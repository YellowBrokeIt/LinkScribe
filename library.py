"""Persistent, local-only SQLite transcript library.

The library stores transcript text and metadata, not original video/audio.
This is intentionally single-user: never expose the existing app publicly.
"""
from __future__ import annotations
import hashlib
import json
import math
import sqlite3
import unicodedata
import re
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from source_highlights import validate_highlights
from sources import parse_source

DB_FILE = Path(__file__).resolve().parent / "data" / "library.sqlite3"
SUBTITLE_NUL_MESSAGE = "Subtitle text contains a NUL character. TXT and JSON retain the original text."
_SOURCE_SUBTITLE_NUL_WARNING = f"transcript.srt / transcript.vtt unavailable: {SUBTITLE_NUL_MESSAGE}"
SRT_TIMING_TEXT_MESSAGE = "SRT cue text resembles a subtitle timing line. Use VTT when available, or TXT/JSON for the original text."
_SOURCE_SRT_TIMING_TEXT_WARNING = f"transcript.srt unavailable: {SRT_TIMING_TEXT_MESSAGE}"
SRT_ASS_TEXT_MESSAGE = "SRT cue text contains a literal ASS control sequence. Use VTT when available, or TXT/JSON for the original text."
_SOURCE_SRT_ASS_TEXT_WARNING = f"transcript.srt unavailable: {SRT_ASS_TEXT_MESSAGE}"
SRT_MARKUP_TEXT_MESSAGE = "SRT cue text contains a literal tag that subtitle readers may interpret as markup. Use VTT when available, or TXT/JSON for the original text."
_SOURCE_SRT_MARKUP_TEXT_WARNING = f"transcript.srt unavailable: {SRT_MARKUP_TEXT_MESSAGE}"
# Recognize common tag-shaped collisions observed in FFmpeg, not arbitrary
# angle brackets in mathematical comparisons or ordinary prose.
_SRT_MARKUP = re.compile(r"</?(?:[A-Za-z0-9_]+(?:[ /][^<>]*)?)?>")
# SRT readers can interpret a timing-shaped payload as a new cue and drop
# the actual speech. Match the leading timestamp pair, not arrows in prose.
_SRT_TIME = r"[+-]?[0-9]+:[+-]?[0-9]+:[+-]?[0-9]+[,.][+-]?[0-9]+"
_SRT_TIMING_PREFIX = re.compile(rf"^{_SRT_TIME}[ \t]*-->[ \t]*{_SRT_TIME}")


def subtitle_payload(segment: dict[str, Any]) -> str:
    """The literal single-line speech and optional label used by both formats."""
    text = str(segment["text"]).strip().replace("\r", " ").replace("\n", " ")
    speaker = str(segment.get("speaker") or "").strip()
    return (f"{speaker}: {text}" if speaker else text).replace("\r", " ").replace("\n", " ")


def srt_timing_collision(payload: str) -> bool:
    return bool(_SRT_TIMING_PREFIX.match(payload))


def srt_ass_collision(payload: str) -> bool:
    """Some SRT readers consume ASS overrides and literal line-break escapes."""
    return any(marker in payload for marker in ("{\\", r"\N", r"\n"))


def srt_markup_collision(payload: str) -> bool:
    """Literal tags can disappear or become formatting in SRT readers."""
    return bool(_SRT_MARKUP.search(payload))


def _source_has_nul(segments: list[dict[str, Any]]) -> bool:
    return any("\x00" in s["text"] or "\x00" in (s.get("speaker") or "") for s in segments)


def _subtitle_text_warnings(prefix: str, segments: list[dict[str, Any]]) -> list[str]:
    if _source_has_nul(segments):
        return [f"{prefix}.srt / {prefix}.vtt unavailable: {SUBTITLE_NUL_MESSAGE}"]
    for segment in segments:
        payload = subtitle_payload(segment)
        if srt_timing_collision(payload):
            return [f"{prefix}.srt unavailable: {SRT_TIMING_TEXT_MESSAGE}"]
        if srt_ass_collision(payload):
            return [f"{prefix}.srt unavailable: {SRT_ASS_TEXT_MESSAGE}"]
        if srt_markup_collision(payload):
            return [f"{prefix}.srt unavailable: {SRT_MARKUP_TEXT_MESSAGE}"]
    return []


def _translation_subtitle_warnings(translations: dict[str, Any]) -> list[str]:
    return [note for lang, items in translations.items()
            for note in _subtitle_text_warnings(f"translation_{lang}", items)]


def _subtitle_note_set(prefix: str) -> set[str]:
    return {f"{prefix}.srt / {prefix}.vtt unavailable: {SUBTITLE_NUL_MESSAGE}",
            *(f"{prefix}.srt unavailable: {message}" for message in (
                SRT_TIMING_TEXT_MESSAGE, SRT_ASS_TEXT_MESSAGE, SRT_MARKUP_TEXT_MESSAGE))}


def _project_subtitle_warnings(warnings: list[str], prefix: str,
                               segments: list[dict[str, Any]]) -> list[str]:
    """Refresh exact availability notices; leave all other provenance intact."""
    current = _subtitle_text_warnings(prefix, segments)
    obsolete = _subtitle_note_set(prefix).difference(current)
    projected = [note for note in warnings if note not in obsolete]
    return projected + [note for note in current if note not in projected]


def _project_translation_warnings(warnings, translations, *, complete):
    # If raw optional data was damaged, only refresh independently admitted
    # targets. A missing target in a complete object is known to be absent.
    for lang, items in translations.items():
        warnings = _project_subtitle_warnings(warnings, f"translation_{lang}", items)
    if complete:
        for lang in ("en", "el"):
            if lang not in translations:
                warnings = _project_subtitle_warnings(warnings, f"translation_{lang}", [])
    return warnings



def _connect():
    DB_FILE.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_FILE, timeout=30)
    try:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout=30000")
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("""CREATE TABLE IF NOT EXISTS transcripts (
          id TEXT PRIMARY KEY,
          source TEXT NOT NULL,
          title TEXT NOT NULL,
          language TEXT NOT NULL,
          method TEXT NOT NULL,
          segments TEXT NOT NULL,
          plain_text TEXT NOT NULL,
          translations TEXT NOT NULL DEFAULT '{}',
          summary TEXT,
          highlights TEXT,
          processing_metadata TEXT NOT NULL DEFAULT '{}',
          created_at REAL NOT NULL,
          updated_at REAL NOT NULL
        )""")
        if "processing_metadata" not in {row[1] for row in connection.execute("PRAGMA table_info(transcripts)")}:
            try:
                connection.execute("ALTER TABLE transcripts ADD COLUMN processing_metadata TEXT NOT NULL DEFAULT '{}'")
            except sqlite3.OperationalError:
                # Another local connection may have completed this additive migration.
                if "processing_metadata" not in {row[1] for row in connection.execute("PRAGMA table_info(transcripts)")}:
                    raise
        if "highlights" not in {row[1] for row in connection.execute("PRAGMA table_info(transcripts)")}:
            try:
                connection.execute("ALTER TABLE transcripts ADD COLUMN highlights TEXT")
            except sqlite3.OperationalError:
                if "highlights" not in {row[1] for row in connection.execute("PRAGMA table_info(transcripts)")}:
                    raise
        connection.execute("CREATE INDEX IF NOT EXISTS idx_transcripts_created ON transcripts(created_at DESC)")
        connection.execute(f"CREATE INDEX IF NOT EXISTS idx_transcripts_seek ON transcripts({_creation_seek_sql()} DESC, id DESC)")
    except BaseException:
        connection.close()
        raise
    return connection


@contextmanager
def _transaction():
    """Commit or roll back, then release the connection even on errors."""
    connection = _connect()
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def _submission_table(connection):
    connection.execute("""CREATE TABLE IF NOT EXISTS submission_receipts (
        request_key TEXT PRIMARY KEY,
        kind TEXT NOT NULL CHECK(kind IN ('link','upload','batch')),
        job_id TEXT NOT NULL
    )""")


def reserve_submission(request_key: str, kind: str, job_id: str,
                       connection: sqlite3.Connection | None = None) -> bool:
    """Reserve once; an optional caller-owned transaction is never committed here."""
    if connection is None:
        with _transaction() as owned:
            return reserve_submission(request_key, kind, job_id, owned)
    _submission_table(connection)
    cursor = connection.execute("""INSERT INTO submission_receipts(request_key,kind,job_id)
        VALUES(?,?,?) ON CONFLICT(request_key) DO NOTHING""", (request_key, kind, job_id))
    return cursor.rowcount == 1


def release_submission(request_key: str, kind: str, job_id: str) -> bool:
    """Remove only the exact receipt for a conclusively rejected dispatch."""
    with _transaction() as connection:
        _submission_table(connection)
        cursor = connection.execute("""DELETE FROM submission_receipts
            WHERE request_key=? AND kind=? AND job_id=?""", (request_key, kind, job_id))
        return cursor.rowcount == 1


def get_submission(request_key: str) -> dict[str, str] | None:
    with _transaction() as connection:
        _submission_table(connection)
        row = connection.execute("SELECT kind,job_id FROM submission_receipts WHERE request_key=?",
                                 (request_key,)).fetchone()
        return {"kind": row[0], "id": row[1]} if row else None


def _unique_json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Reject ambiguous keys instead of silently retaining the last value."""
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate stored JSON object key")
        result[key] = value
    return result


def _read_processing_metadata(raw: Any) -> dict[str, Any]:
    """Recover a JSON-safe read view without changing saved provenance."""
    notice = "Saved processing metadata could not be fully read; the library record was not changed."
    try:
        metadata = json.loads(raw, object_pairs_hook=_unique_json_object)
        if not isinstance(metadata, dict):
            raise ValueError("Invalid metadata object")
    except (ValueError, TypeError, RecursionError):
        return {"warnings": [notice]}

    valid = []
    damaged = False
    warnings = metadata.get("warnings", [])
    if not isinstance(warnings, list):
        damaged = True
    else:
        for warning in warnings:
            if not isinstance(warning, str):
                damaged = True
                continue
            try:
                # Validate each entry against the same bounds as the batch
                # warning reader before validating the complete metadata.
                # One oversized warning must not discard healthy warnings.
                _processing_metadata_json({"warnings": [warning]})
            except ValueError:
                damaged = True
            else:
                valid.append(warning)
    if damaged:
        metadata["warnings"] = valid
    try:
        _processing_metadata_json(metadata)
    except ValueError:
        # Do not expose malformed or prohibited provenance. Preserve readable
        # warnings if they are independently valid; the raw row is untouched.
        metadata = {"warnings": valid}
        try:
            _processing_metadata_json(metadata)
        except ValueError:
            metadata = {"warnings": []}
        damaged = True
    if damaged and notice not in metadata["warnings"]:
        metadata["warnings"].append(notice)
    return metadata


def _check_optional_json_value(value: Any) -> None:
    """Check export safety without serializing another copy of a transcript."""
    if isinstance(value, str):
        value.encode("utf-8")
    elif isinstance(value, float) and not math.isfinite(value):
        raise ValueError("Non-finite optional JSON number")
    elif isinstance(value, dict):
        for key, item in value.items():
            key.encode("utf-8")
            _check_optional_json_value(item)
    elif isinstance(value, list):
        for item in value:
            _check_optional_json_value(item)


def _decode_optional_json(raw: Any) -> Any:
    """Reject stored JSON values that cannot be represented faithfully in UTF-8 exports."""
    def reject_constant(_value: str) -> Any:
        raise ValueError("Non-finite optional JSON number")

    def finite_float(value: str) -> float:
        number = float(value)
        if not math.isfinite(number):
            reject_constant(value)
        return number

    decoded = json.loads(raw, parse_constant=reject_constant,
                         parse_float=finite_float, object_pairs_hook=_unique_json_object)
    _check_optional_json_value(decoded)
    return decoded


def _recover_saved_translation(raw: Any, segments: list[dict[str, Any]]) -> dict[str, Any]:
    """Isolate a damaged target only in an unambiguous two-target record.

    This is a read-only fallback. Raw backup validation remains strict. An
    ambiguous or unsupported document (including duplicate keys) is not
    recoverable. Nonfinite values and escaped surrogates may be parsed here
    solely to isolate them; the surviving target must pass all prior checks.
    """
    from library_backup import _validate_timed_enhancements

    try:
        decoded = json.loads(raw, object_pairs_hook=_unique_json_object)
        if not isinstance(decoded, dict) or set(decoded) != {"en", "el"}:
            return {}
    except (ValueError, TypeError, RecursionError):
        return {}
    valid = {}
    for lang, items in decoded.items():
        try:
            _check_optional_json_value(items)
            _validate_timed_enhancements(segments, {lang: items}, None)
        except (ValueError, TypeError, RecursionError):
            continue
        valid[lang] = items
    return valid if len(valid) == 1 else {}


class UnreadableTranscript(ValueError):
    """The mandatory source is damaged; never substitute or rewrite it."""


_UNREADABLE_SOURCE = "Saved transcript data could not be read; the library record was not changed."


def _decode_source_segments(raw: Any) -> list[dict[str, Any]]:
    # Preserve readable legacy ordering, but never accept malformed source
    # shape, timestamps, text or ambiguous JSON in a read or a write.
    from library_backup import _validate_segments

    try:
        segments = _decode_optional_json(raw)
        _validate_segments(segments)
        return segments
    except (ValueError, TypeError, RecursionError, OverflowError) as exc:
        raise UnreadableTranscript(_UNREADABLE_SOURCE) from exc


def _fetch_source_row(connection: sqlite3.Connection, query: str, identifier: str) -> sqlite3.Row | None:
    try:
        return connection.execute(query, (identifier,)).fetchone()
    except sqlite3.OperationalError as exc:
        # sqlite3 can fail while decoding stored TEXT, before JSON admission.
        # Do not relabel locks, disk failures or unrelated columns as damage.
        if str(exc).startswith("Could not decode to UTF-8 column 'segments' "):
            raise UnreadableTranscript(_UNREADABLE_SOURCE) from exc
        raise


def _row(row: sqlite3.Row) -> dict[str, Any]:
    # Import lazily because the backup module also uses the library. Reuse its
    # existing admission contract rather than invent a second timestamp schema.
    from library_backup import BackupError, _validate_timed_enhancements

    data = dict(row)
    for field in _CORE_TEXT_FIELDS:
        data[field] = _read_core_text(data[field], data.pop(f"_{field}_encoding"), field)
    data["segments"] = _decode_source_segments(data["segments"])
    data["processing_metadata"] = _read_processing_metadata(data.get("processing_metadata"))
    # Older backups and recordings can lack current subtitle-text warnings.
    # Derive availability from admitted source without changing provenance.
    metadata = data["processing_metadata"]
    warnings = _project_subtitle_warnings(metadata.get("warnings", []), "transcript", data["segments"])
    if warnings or "warnings" in metadata:
        metadata["warnings"] = warnings
    for field in ("created_at", "updated_at"):
        if data[field] is None:
            label = "creation time" if field == "created_at" else "revision"
            warning = f"Saved transcript {label} is unreadable; the library record was not changed."
            warnings = data["processing_metadata"].setdefault("warnings", [])
            if warning not in warnings:
                warnings.append(warning)
    cached_plain = _decode_plain_text(data["plain_text"], data.pop("_plain_encoding"))
    if cached_plain is None:
        data["plain_text"] = _plain(data["segments"])
        warning = "Saved search text was unreadable; rebuilt from the transcript for this read. The library record was not changed."
        warnings = data["processing_metadata"].setdefault("warnings", [])
        if warning not in warnings:
            warnings.append(warning)
    else:
        data["plain_text"] = cached_plain
    # Decode optional enhancements independently. A broken saved translation or
    # summary must not make intact source text or the other enhancement vanish.
    # This is a read-only recovery view; strict backups still inspect raw rows.
    translations_complete = True
    for key, fallback, label in (("translations", {}, "translations"),
                                 ("summary", None, "summary")):
        raw = data[key]
        try:
            decoded = _decode_optional_json(raw) if key != "summary" or raw is not None else None
            if key == "translations" and decoded != {}:
                _validate_timed_enhancements(data["segments"], decoded, None)
            elif key == "summary" and decoded not in (None, {}):
                _validate_timed_enhancements(data["segments"], {}, decoded)
            data[key] = decoded
        except (ValueError, TypeError, RecursionError) as exc:
            if key == "translations":
                translations_complete = False
            recovered = (_recover_saved_translation(raw, data["segments"])
                         if key == "translations" else {})
            data[key] = recovered if recovered else fallback
            if recovered:
                warning = ("One saved translation could not be decoded as a valid enhancement; "
                           "the other translation, original transcript and stored data are retained.")
            else:
                qualifier = " as a valid enhancement" if isinstance(exc, BackupError) else ""
                warning = (f"Saved {label} could not be decoded{qualifier}; the original transcript "
                           "and stored data are retained.")
            warnings = data["processing_metadata"].setdefault("warnings", [])
            if warning not in warnings:
                warnings.append(warning)
    # A missing saved target can be generated after the initial export. Its
    # current subtitle availability is derived from admitted translation data,
    # not from the bounded history saved with the original recognition.
    warnings = _project_translation_warnings(metadata.get("warnings", []), data["translations"],
                                            complete=translations_complete)
    if warnings or "warnings" in metadata:
        metadata["warnings"] = warnings
    try:
        data["highlights"] = (_decode_optional_json(data["highlights"])
                              if data.get("highlights") is not None else None)
        if data["highlights"] is not None:
            validate_highlights(data["highlights"], data["segments"])
    except (ValueError, RecursionError):
        data["highlights"] = None
        warning = "Saved source highlights were damaged or no longer matched the transcript. Create them again; the original transcript is retained."
        warnings = data["processing_metadata"].get("warnings", [])
        data["processing_metadata"]["warnings"] = (warnings if isinstance(warnings, list) else []) + [warning]
    return data


def _plain(segments: list[dict[str, Any]]) -> str:
    return "\n".join(str(s.get("text", "")).strip().replace("\n", " ") for s in segments)


# CAST(TEXT AS BLOB) returns bytes in the database's native encoding, not
# necessarily UTF-8. Legacy explicit BLOB caches retain their UTF-8 contract.
_PLAIN_ENCODING_SQL = "CASE WHEN typeof(plain_text)='text' THEN (SELECT encoding FROM pragma_encoding) ELSE 'UTF-8' END"
_CORE_TEXT_FIELDS = ("source", "title", "language", "method")


def _timestamp_sql(field: str) -> str:
    """Project only finite nonnegative native numbers, never decode damaged TEXT."""
    return (f"CASE WHEN typeof({field}) IN ('integer','real') AND {field} >= 0 "
            f"AND {field} <= 1.7976931348623157e308 THEN {field} END")


def _creation_seek_sql() -> str:
    return f"coalesce({_timestamp_sql('created_at')}, -1)"


def _core_encoding_sql(field: str) -> str:
    return f"CASE WHEN typeof({field})='text' THEN (SELECT encoding FROM pragma_encoding) END"


def _decode_plain_text(value: Any, encoding: str) -> str | None:
    if isinstance(value, str):
        return value
    if isinstance(value, bytes):
        try:
            return value.decode(encoding)
        except UnicodeDecodeError:
            pass
    return None


def _read_core_text(value: Any, encoding: str | None, field: str) -> str:
    decoded = _decode_plain_text(value, encoding) if encoding is not None else None
    if decoded is None:
        raise UnreadableTranscript(f"Saved transcript {field} could not be read; the library record was not changed.")
    return decoded


def _recover_plain(raw: Any) -> str | None:
    try:
        return _plain(_decode_source_segments(raw))
    except UnreadableTranscript:
        return None


def _processing_metadata_json(value: Any) -> str:
    """Bound configuration provenance; never accept audio, vectors or credentials."""
    if value is None:
        value = {}
    if not isinstance(value, dict):
        raise ValueError("Processing metadata must be an object.")
    nodes = 0
    forbidden = {"audio", "embeddings", "embedding", "waveform", "voiceprint", "samples",
                 "token", "hf_token", "api_key", "authorization"}

    def visit(item, depth=0):
        nonlocal nodes
        nodes += 1
        if depth > 8 or nodes > 1024:
            raise ValueError("Processing metadata is too deeply nested or complex.")
        if item is None or isinstance(item, bool):
            return
        if isinstance(item, (int, float)):
            try:
                if not math.isfinite(item):
                    raise ValueError("Processing metadata contains a non-finite number.")
            except OverflowError as exc:
                raise ValueError("Processing metadata contains an oversized number.") from exc
        elif isinstance(item, str):
            if len(item) > 4096:
                raise ValueError("Processing metadata contains an oversized string.")
            item.encode("utf-8")
        elif isinstance(item, dict):
            if len(item) > 64:
                raise ValueError("Processing metadata contains too many fields.")
            for key, entry in item.items():
                if not isinstance(key, str) or len(key) > 80 or key.lower() in forbidden:
                    raise ValueError("Processing metadata contains a prohibited field.")
                key.encode("utf-8")
                visit(entry, depth + 1)
        elif isinstance(item, list):
            if len(item) > 100:
                raise ValueError("Processing metadata contains an oversized list.")
            for entry in item:
                visit(entry, depth + 1)
        else:
            raise ValueError("Processing metadata contains an unsupported value.")

    # A successful edit adds one fixed boolean marker. Reserve its exact
    # overhead separately so previously valid provenance remains editable.
    # No nested marker or arbitrary value receives this allowance.
    bounded = ({key: entry for key, entry in value.items() if key != "user_edited"}
               if value.get("user_edited") is True else value)
    try:
        visit(bounded)
        encoded = json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        bounded_encoded = (encoded if bounded is value else
                           json.dumps(bounded, ensure_ascii=False, allow_nan=False, separators=(",", ":")))
        if len(bounded_encoded.encode("utf-8")) > 32768:
            raise ValueError("Processing metadata exceeds 32 KiB.")
    except (UnicodeError, RecursionError) as exc:
        raise ValueError("Processing metadata is not valid bounded Unicode JSON.") from exc
    return encoded


def save(identifier: str, source: str, title: str, language: str, method: str,
         segments: list[dict[str, Any]], translations: dict[str, Any] | None = None,
         summary: dict[str, Any] | None = None, processing_metadata: dict[str, Any] | None = None,
         highlights: dict[str, Any] | None = None) -> None:
    now = time.time()
    metadata_json = _processing_metadata_json(processing_metadata)
    if highlights is not None:
        validate_highlights(highlights, segments)
    with _transaction() as connection, _guard_edit_triggers(connection):
        cursor = connection.execute("""INSERT INTO transcripts
          (id,source,title,language,method,segments,plain_text,translations,summary,processing_metadata,highlights,created_at,updated_at)
          VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
          (identifier, source, title, language, method,
           json.dumps(segments, ensure_ascii=False), _plain(segments),
           json.dumps(translations or {}, ensure_ascii=False),
           json.dumps(summary, ensure_ascii=False) if summary else None, metadata_json,
           json.dumps(highlights, ensure_ascii=False, allow_nan=False) if highlights is not None else None, now, now))
        if cursor.rowcount != 1:
            raise EditConflict("The local library did not confirm the new transcript. No records were changed.")


def set_highlights(identifier: str, highlights: dict[str, Any]) -> bool:
    """Bind derived excerpts to the current source atomically, preserving edits."""
    return set_highlights_revision(identifier, highlights) is not None


def set_highlights_revision(identifier: str, highlights: dict[str, Any],
                            *, expected_updated_at: float | None = None,
                            expected_source_fingerprint: str | None = None) -> float | None:
    """Return the exact committed revision; optionally require the caller's revision."""
    with _transaction() as connection, _guard_edit_triggers(connection):
        connection.execute("BEGIN IMMEDIATE")
        row = _select_mutation_source(connection, identifier)
        if row is None:
            return None
        _require_source_fingerprint(row, expected_source_fingerprint)
        if expected_updated_at is not None and (
                not math.isfinite(expected_updated_at) or row["updated_at"] != expected_updated_at):
            raise EditConflict("The saved transcript changed. Reload it before selecting highlights.")
        validate_highlights(highlights, _decode_source_segments(row["segments"]))
        revision = _next_revision(row["updated_at"])
        cursor = connection.execute("UPDATE transcripts SET highlights=?, updated_at=? WHERE id=?",
                                    (json.dumps(highlights, ensure_ascii=False, allow_nan=False), revision, identifier))
        if cursor.rowcount != 1:
            raise EditConflict("The local library did not confirm the highlights. No records were changed.")
    return revision


def _generation_target(connection, identifier, kind, expected_updated_at, expected_source_fingerprint=None):
    """Strictly read the source and only the target column that may be changed."""
    from library_backup import _validate_timed_enhancements

    if kind not in {"en", "el", "summary"}:
        raise ValueError("Unsupported saved enhancement.")
    row = _select_mutation_source(connection, identifier)
    if row is None:
        return None
    _require_source_fingerprint(row, expected_source_fingerprint)
    if (type(expected_updated_at) not in (int, float)
            or not math.isfinite(expected_updated_at)
            or row["updated_at"] != expected_updated_at):
        raise EditConflict("The saved transcript changed. Reload it before generating output.")
    segments = _decode_source_segments(row["segments"])
    column = "summary" if kind == "summary" else "translations"
    raw = connection.execute(f"SELECT CAST({column} AS BLOB) FROM transcripts WHERE id=?",
                             (identifier,)).fetchone()[0]
    try:
        existing = _decode_optional_json(raw) if raw is not None else None
        if kind == "summary":
            _validate_timed_enhancements(segments, {}, existing)
        else:
            _validate_timed_enhancements(segments, existing, None)
    except (ValueError, TypeError, RecursionError, OverflowError) as exc:
        raise EditConflict("Stored enhancement data is damaged; no stored data was changed.") from exc
    if (existing not in (None, {}) if kind == "summary" else kind in existing):
        raise EditConflict("This enhancement already exists; the saved result was retained.")
    return row, segments, column, existing


def generation_source(identifier: str, kind: str, *, expected_updated_at: float,
                      expected_source_fingerprint: str | None = None):
    """Admit missing output before a model request, without rewriting anything."""
    with _transaction() as connection:
        connection.execute("BEGIN")
        target = _generation_target(connection, identifier, kind, expected_updated_at, expected_source_fingerprint)
        if target is None:
            return None
        row, segments, _, _ = target
        return segments, _read_core_text(row["language"], row["_language_encoding"], "language")


def add_generated_enhancement(identifier: str, kind: str, value: Any,
                              *, expected_updated_at: float,
                              expected_source_fingerprint: str | None = None) -> float | None:
    """Append a missing result to exactly the saved revision used for inference.

    Never merge into the lossy interactive recovery view: damaged raw output
    must remain untouched. Existing summaries/targets are not overwritten.
    """
    from library_backup import _validate_timed_enhancements, BackupError

    with _transaction() as connection, _guard_edit_triggers(connection):
        connection.execute("BEGIN IMMEDIATE")
        target = _generation_target(connection, identifier, kind, expected_updated_at, expected_source_fingerprint)
        if target is None:
            return None
        row, segments, column, existing = target
        if kind == "summary":
            if not isinstance(value, dict) or not value:
                raise BackupError("No summary was returned.")
            combined = value
            _validate_timed_enhancements(segments, {}, combined)
        else:
            combined = {**existing, kind: value}
            _validate_timed_enhancements(segments, combined, None)
        encoded = json.dumps(combined, ensure_ascii=False, allow_nan=False)
        _decode_optional_json(encoded)
        revision = _next_revision(row["updated_at"])
        cursor = connection.execute(f"UPDATE transcripts SET {column}=?, updated_at=? WHERE id=?",
                                    (encoded, revision, identifier))
        if cursor.rowcount != 1:
            raise EditConflict("The local library did not confirm the enhancement. No records were changed.")
        return revision


def _core_projection() -> str:
    return ",".join(f"CAST({f} AS BLOB) AS {f},{_core_encoding_sql(f)} AS _{f}_encoding"
                    for f in _CORE_TEXT_FIELDS)


def _require_source_fingerprint(row: sqlite3.Row, expected: str | None) -> None:
    if expected is not None:
        source = _read_core_text(row["source"], row["_source_encoding"], "source")
        if hashlib.sha256(source.encode("utf-8")).hexdigest() != expected:
            raise EditConflict("Saved source identity changed. Open the library independently to inspect it.")


def _select_mutation_source(connection: sqlite3.Connection, identifier: str) -> sqlite3.Row | None:
    """Recheck mandatory metadata inside the source write transaction."""
    row = _fetch_source_row(connection, f"SELECT segments,{_timestamp_sql('updated_at')} AS updated_at,{_core_projection()} "
                            "FROM transcripts WHERE id=?", identifier)
    if row is not None:
        for field in _CORE_TEXT_FIELDS:
            _read_core_text(row[field], row[f"_{field}_encoding"], field)
    return row


def _select_record(connection: sqlite3.Connection, identifier: str) -> sqlite3.Row | None:
    # Fetch optional derived data and provenance as bytes so malformed SQLite
    # TEXT cannot prevent the original transcript from being decoded. Decode
    # mandatory text strictly in the database's native encoding; keep the
    # strict raw backup reader unchanged. Both ordinary reads and batch
    # exports use the caller's existing connection/snapshot.
    core = _core_projection()
    return _fetch_source_row(connection, f"""SELECT id,{core},segments,CAST(plain_text AS BLOB) AS plain_text,
        {_PLAIN_ENCODING_SQL} AS _plain_encoding,
        CAST(translations AS BLOB) AS translations,CAST(summary AS BLOB) AS summary,
        CAST(highlights AS BLOB) AS highlights,
        CAST(processing_metadata AS BLOB) AS processing_metadata,
        {_timestamp_sql("created_at")} AS created_at,{_timestamp_sql("updated_at")} AS updated_at FROM transcripts WHERE id=?""", identifier)


def record_exists(identifier: str) -> bool:
    """Check identity only, including a saved row whose payload is damaged."""
    with _transaction() as connection:
        return connection.execute("SELECT 1 FROM transcripts WHERE id=?", (identifier,)).fetchone() is not None


def source_identity_matches(identifier: str, source: str) -> bool | None:
    """Check only the native source identity, without decoding transcript payloads.

    None means the row is absent; False includes a damaged source storage type.
    Compare native bytes so URL spelling, Unicode and embedded NULs stay exact.
    """
    if not DB_FILE.exists():
        return None
    # Polling a completed job must not initialize/migrate the library or
    # hold the app lock through the ordinary 30-second write timeout.
    connection = sqlite3.connect(DB_FILE.resolve().as_uri() + "?mode=ro",
                                 uri=True, timeout=1.0)
    try:
        row = connection.execute("""SELECT typeof(source)='text' AND
            CAST(source AS BLOB)=CAST(? AS BLOB) FROM transcripts WHERE id=?""",
                                 (source, identifier)).fetchone()
    finally:
        connection.close()
    return None if row is None else bool(row[0])


def get(identifier: str) -> dict[str, Any] | None:
    with _transaction() as connection:
        row = _select_record(connection, identifier)
    return _row(row) if row else None


def append_processing_warning(identifier: str, warning: str) -> bool:
    """Append a post-save warning without touching source or derived content."""
    with _transaction() as connection:
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute(f"SELECT CAST(processing_metadata AS BLOB),{_timestamp_sql('updated_at')} AS updated_at "
                                 "FROM transcripts WHERE id=?", (identifier,)).fetchone()
        if row is None:
            return False
        metadata = _decode_optional_json(row[0])
        _processing_metadata_json(metadata)
        if not isinstance(metadata, dict):
            raise ValueError("Invalid processing metadata")
        warnings = metadata.setdefault("warnings", [])
        if not isinstance(warnings, list) or any(not isinstance(item, str) for item in warnings):
            raise ValueError("Invalid processing warnings")
        if warning in warnings:
            return True
        warnings.append(warning)
        connection.execute("UPDATE transcripts SET processing_metadata=?,updated_at=? WHERE id=?",
                           (_processing_metadata_json(metadata), _next_revision(row[1]), identifier))
        return True


def get_processing_warnings(identifiers: list[str]) -> dict[str, list[str]]:
    """Read saved warnings without rebuilding exports or decoding ordinary source rows.

    Every existing selected ID is returned, even with no warnings. Missing
    IDs are omitted; damaged metadata is represented by a warning, not absence.
    """
    from library_backup import _validate_timed_enhancements

    identifiers = list(dict.fromkeys(identifier for identifier in identifiers if identifier))
    if not identifiers:
        return {}
    result = {}
    connection = _connect()
    try:
        # Decode malformed SQLite TEXT per row rather than aborting fetchall.
        connection.text_factory = lambda raw: raw.decode("utf-8", errors="surrogateescape")
        notice = "Saved processing warnings could not be fully read; the library record was not changed."
        # Keep every chunk in the same WAL read snapshot. Closing the
        # connection ends the read transaction even if decoding fails.
        connection.execute("BEGIN")
        # Recent batch history can contain up to 1,000 items; keep each query
        # below the parameter limit of older supported SQLite builds.
        for offset in range(0, len(identifiers), 500):
            selected = identifiers[offset:offset + 500]
            # A legacy JSON writer may escape any ASCII arrow character.
            # This is only a conservative prefilter; decoded text is still
            # validated below, so literal escape spellings cannot add warnings.
            # Literal backslashes are doubled or Unicode-escaped in JSON.
            # Tag openers may also be literal or Unicode-escaped.
            markers = (r"\u0000", r"*\u002[dD]*", r"*\u003[eE]*", r"\\", r"*\u005[cC]*", r"*\u003[cC]*")
            rows = connection.execute(
                "SELECT id,processing_metadata, (typeof(segments)='blob' OR "
                "instr(segments, ?) > 0 OR instr(segments, '-->') > 0 OR "
                "segments GLOB ? OR segments GLOB ? OR instr(segments, ?) > 0 OR "
                "segments GLOB ? OR instr(segments, '<') > 0 OR segments GLOB ?) AS source_candidate, "
                "(typeof(translations)='blob' OR instr(translations, ?) > 0 OR "
                "instr(translations, '-->') > 0 OR translations GLOB ? OR "
                "translations GLOB ? OR instr(translations, ?) > 0 OR "
                "translations GLOB ? OR instr(translations, '<') > 0 OR translations GLOB ?) AS translation_candidate FROM transcripts WHERE id IN (" +
                ",".join("?" for _ in selected) + ")", [*markers, *markers, *selected]).fetchall()
            for row in rows:
                try:
                    # Only an actual empty JSON object is warning-free; empty
                    # stored bytes or text are damaged provenance.
                    raw = row["processing_metadata"]
                    if isinstance(raw, str):
                        raw.encode("utf-8")
                    elif not isinstance(raw, bytes):
                        raise ValueError("Invalid metadata type")
                    metadata = json.loads(raw, object_pairs_hook=_unique_json_object)
                    if not isinstance(metadata, dict):
                        raise ValueError("Invalid metadata object")
                    warnings = metadata.get("warnings", [])
                    if not isinstance(warnings, list) or len(warnings) > 100:
                        raise ValueError("Invalid warnings list")
                except (ValueError, RecursionError):
                    valid = [notice]
                else:
                    valid = []
                    damaged = False
                    for warning in warnings:
                        if not isinstance(warning, str) or not warning.strip():
                            continue
                        try:
                            _processing_metadata_json({"warnings": [warning]})
                        except ValueError:
                            damaged = True
                        else:
                            valid.append(warning)
                    # Preserve the legacy blank/nonstring filtering, but enforce
                    # the same provenance bounds as the individual record reader.
                    metadata["warnings"] = valid
                    try:
                        _processing_metadata_json(metadata)
                    except ValueError:
                        damaged = True
                        try:
                            _processing_metadata_json({"warnings": valid})
                        except ValueError:
                            valid = []
                    if damaged:
                        valid.append(notice)
                # Older recordings, source edits and later generation may
                # lack a current subtitle warning. Decode only candidates,
                # in this same SQLite read snapshot, independently of any
                # damage to historical processing metadata.
                source_check = (bool(row["source_candidate"])
                                or not _subtitle_note_set("transcript").isdisjoint(valid))
                translation_check = (bool(row["translation_candidate"])
                                     or any(not _subtitle_note_set(f"translation_{lang}").isdisjoint(valid)
                                            for lang in ("en", "el")))
                if source_check or translation_check:
                    candidate = connection.execute(
                        "SELECT CAST(segments AS BLOB) AS source, "
                        "CASE WHEN ? THEN CAST(translations AS BLOB) END AS translations "
                        "FROM transcripts WHERE id=?",
                        (translation_check, row["id"])).fetchone()
                    if candidate["source"] is not None:
                        try:
                            segments = _decode_source_segments(candidate["source"])
                        except UnreadableTranscript:
                            # Do not infer export availability from damaged source.
                            pass
                        else:
                            if source_check:
                                valid = _project_subtitle_warnings(valid, "transcript", segments)
                            if translation_check:
                                raw = candidate["translations"]
                                complete = True
                                try:
                                    translations = _decode_optional_json(raw)
                                    _validate_timed_enhancements(segments, translations, None)
                                except (ValueError, TypeError, RecursionError, OverflowError):
                                    complete = False
                                    translations = _recover_saved_translation(raw, segments)
                                valid = _project_translation_warnings(valid, translations, complete=complete)
                result[row["id"]] = list(dict.fromkeys(valid))
    finally:
        connection.close()
    return result


def _search_key(value: str | None) -> str | None:
    """Canonical, Unicode caseless search without changing stored text."""
    if value is None:
        return None
    return unicodedata.normalize("NFC", unicodedata.normalize("NFD", value).casefold())


# Modern Greek keyboards often omit tonos, especially in capitalized queries.
# Fold only modern Greek tonos; preserve diaeresis and non-Greek accents.
_GREEK_TONOS_PAIRS = tuple(zip("άέήίόύώΐΰ", "αεηιουωϊϋ"))
_GREEK_TONOS = dict((ord(accented), ord(plain)) for accented, plain in _GREEK_TONOS_PAIRS)
_GREEK_SEARCH_LETTERS = frozenset("αβγδεζηθικλμνξοπρστυφχψωϊϋ")


def _greek_unaccented_search_key(value: str | None) -> str | None:
    key = _search_key(value)
    if key is None or key.isascii():
        return key
    # Non-ASCII str.translate visits every code point through its mapping.
    # These nine disjoint single-character replacements have the same
    # semantics but use the interpreter's fast native string searches.
    # No replacement can introduce another accented source character.
    for accented, plain in _GREEK_TONOS_PAIRS:
        key = key.replace(accented, plain)
    return key


def _ordinary_phrase(term: str) -> bool:
    return " " in term and term == " ".join(term.split())


def _search_text_matches(value: str | None, term: str, search_key) -> int:
    """Treat an ASR segment separator as a space for ordinary phrase search."""
    key = search_key(value)
    if key is None:
        return 0
    if term in key:
        return 1
    # Preserve exact literal matches (including explicitly entered newlines).
    # The additional view does not alter the stored text or preview.
    if _ordinary_phrase(term):
        # Normalize bounded windows, retaining enough overlap for a match
        # across windows. Avoid retrying a long regex at every repeated word
        # and avoid constructing another full transcript-sized search view.
        tail = ""
        overlap = len(term) - 1
        for offset in range(0, len(key), 65536):
            chunk = re.sub(r"\s+", " ", key[offset:offset + 65536])
            if tail.endswith(" ") and chunk.startswith(" "):
                chunk = chunk[1:]
            window = tail + chunk
            if term in window:
                return 1
            tail = window[-overlap:]
        return 0
    return int(" " in term and "\n" in key and term in key.replace("\n", " "))


def _saved_translation_matches(raw_source: bytes, raw_translations: bytes,
                               term: str, search_key) -> int:
    """Search only the same structurally admitted translations as the editor."""
    from library_backup import _validate_timed_enhancements

    # Most source-only records need no source JSON decoding at all.
    if raw_translations in (None, b'{}', b'{\x00}\x00', b'\x00{\x00}'):
        return 0
    try:
        segments = _decode_source_segments(raw_source)
    except UnreadableTranscript:
        return 0
    try:
        translations = _decode_optional_json(raw_translations)
        _validate_timed_enhancements(segments, translations, None)
    except (ValueError, TypeError, RecursionError, OverflowError):
        translations = _recover_saved_translation(raw_translations, segments)
    # Never match serialized keys, speaker metadata or a phrase spanning
    # two different target languages. Do not repair or mutate the saved row.
    return int(any(_search_text_matches(_plain(items), term, search_key) for items in translations.values()))


def _source_link_identity(value: str | None) -> tuple[str, str] | None:
    """Use the existing allowlist for local lookup only, never for acquisition."""
    if value is None or len(value) > 2048:
        return None
    try:
        source = parse_source(value)
    except ValueError:
        return None
    # Video IDs are case-sensitive; the provider is part of the identity.
    # The Vimeo player/page distinction is relevant to acquisition, not to
    # finding transcripts already saved for that same video.
    return source.provider, source.video_id


def list_page(query: str = "", limit: int = 50, *, before: tuple[float, str] | None = None) -> dict[str, Any]:
    """Seek through a stable descending order, including equal creation times."""
    limit = min(max(int(limit), 1), 100)
    clauses = []
    parameters = []
    with _transaction() as connection:
        # SQLite cannot pass malformed TEXT to Python callbacks. Use BLOBs
        # and a lazy fallback to the mandatory source only for unreadable caches.
        connection.create_function("linkscribe_decode_plain", 2, _decode_plain_text, deterministic=True)
        connection.create_function("linkscribe_recover_plain", 1, _recover_plain, deterministic=True)
        plain = (f"coalesce(linkscribe_decode_plain(CAST(plain_text AS BLOB), {_PLAIN_ENCODING_SQL}), "
                 "linkscribe_recover_plain(CAST(segments AS BLOB)))")
        # SQLite substr(TEXT) stops at an embedded NUL. Saved source text
        # explicitly permits NUL, so a matching record could have a truncated
        # or empty preview even when its complete transcript remained intact.
        # Slice the decoded text by Unicode code points before passing the
        # preview back to SQLite. Keep the existing lazy recovery and bound.
        def preview(value):
            return value[:180] if value is not None else None
        connection.create_function("linkscribe_decode_preview", 2,
            lambda value, encoding: preview(_decode_plain_text(value, encoding)), deterministic=True)
        connection.create_function("linkscribe_recover_preview", 1,
            lambda raw: preview(_recover_plain(raw)), deterministic=True)
        preview_sql = (f"coalesce(linkscribe_decode_preview(CAST(plain_text AS BLOB), {_PLAIN_ENCODING_SQL}), "
                       "linkscribe_recover_preview(CAST(segments AS BLOB)))")
        # Mandatory metadata is not a derived cache. Isolate damaged fields
        # in the list without searching fabricated placeholders.
        def core_text(field):
            return (f"CASE WHEN typeof({field})='text' THEN "
                    f"linkscribe_decode_plain(CAST({field} AS BLOB), (SELECT encoding FROM pragma_encoding)) END")
        title = core_text("title")
        core = ",".join(f"coalesce({core_text(field)}, 'Saved {field} unreadable.') AS {field}"
                        for field in _CORE_TEXT_FIELDS)
        if query:
            # SQLite LIKE folds ASCII only; preserve literal Unicode search.
            term = _search_key(query)
            # Unaccented modern Greek queries also find accented spelling.
            # An explicitly accented query remains exact (πότε vs ποτέ).
            search_key = _search_key
            if (term == term.translate(_GREEK_TONOS)
                    and any(letter in _GREEK_SEARCH_LETTERS for letter in term)):
                search_key = _greek_unaccented_search_key
            connection.create_function("linkscribe_search_key", 1, search_key, deterministic=True)
            connection.create_function("linkscribe_source_matches", 1,
                lambda value: _search_text_matches(value, term, search_key), deterministic=True)
            connection.create_function("linkscribe_translation_matches", 2,
                lambda raw_source, raw_translations: _saved_translation_matches(
                    raw_source, raw_translations, term, search_key), deterministic=True)
            # CASE short-circuits translation decoding when the original title
            # or text matches, preserving the cheap original-search route.
            # Ordinary phrases use the same whitespace view for titles as
            # source/translation text. Explicit whitespace remains literal
            # for titles, which have no ASR segment separators.
            if _ordinary_phrase(term):
                title_match = f"linkscribe_source_matches({title}) = 1"
            else:
                title_match = f"instr(linkscribe_search_key({title}), ?) > 0"
                parameters.append(term)
            # A pasted supported video link also searches saved source identity.
            # Keep ordinary title/text/translation matches, including URLs
            # quoted in spoken text. No new parser routes or network calls.
            link_identity = _source_link_identity(query)
            link_match = ""
            if link_identity is not None:
                connection.create_function("linkscribe_saved_link_matches", 1,
                    lambda value: int(_source_link_identity(value) == link_identity), deterministic=True)
                link_match = f"WHEN linkscribe_saved_link_matches({core_text('source')}) = 1 THEN 1 "
            clauses.append(f"(CASE {link_match}WHEN {title_match} "
                           f"OR linkscribe_source_matches({plain}) = 1 THEN 1 "
                           "ELSE linkscribe_translation_matches(CAST(segments AS BLOB), "
                           "CAST(translations AS BLOB)) END = 1)")
        created = _timestamp_sql("created_at")
        updated = _timestamp_sql("updated_at")
        # -1 is only a seek key: all admissible creation times are >= 0.
        # Keep damaged rows visible after healthy ones, ordered by ID.
        sort_key = _creation_seek_sql()
        select = f"""SELECT id,{core},coalesce({preview_sql}, 'Saved search text and transcript unreadable.') preview,
                {created} AS created_at,{updated} AS updated_at FROM transcripts"""
        order = f"{sort_key} DESC, id DESC"

        def fetch(extra, args, ordering, count):
            conditions = clauses + extra
            where = " WHERE " + " AND ".join(conditions) if conditions else ""
            return connection.execute(select + where + f" ORDER BY {ordering} LIMIT ?",
                                      (*parameters, *args, count)).fetchall()

        if before is None:
            rows = fetch([], (), order, limit + 1)
        else:
            # One snapshot across both disjoint index ranges. The equal-time
            # range can seek by ID even if thousands of rows share a timestamp.
            connection.execute("BEGIN")
            timestamp, identifier = before
            rows = fetch([f"{sort_key} = ?", "id < ?"], (timestamp, identifier),
                         "id DESC", limit + 1)
            if len(rows) < limit + 1:
                rows += fetch([f"{sort_key} < ?"], (timestamp,), order, limit + 1 - len(rows))
    items = [dict(row) for row in rows[:limit]]
    cursor = None
    if len(rows) > limit:
        last = items[-1]
        cursor = {"created_at": last["created_at"] if last["created_at"] is not None else -1, "id": last["id"]}
    return {"items": items, "next_cursor": cursor}


def list_items(query: str = "", limit: int = 50) -> list[dict[str, Any]]:
    return list_page(query, limit)["items"]


class EditConflict(ValueError):
    """A saved transcript changed since the editor's snapshot."""


def _next_revision(previous: float) -> float:
    """Advance only a valid persisted token, even if wall time retreats."""
    if type(previous) not in (int, float) or not math.isfinite(previous) or previous < 0:
        raise EditConflict("The saved transcript revision is damaged; the original record is retained.")
    now = time.time()
    if not math.isfinite(now) or now < 0:
        raise EditConflict("The current clock cannot produce a safe transcript revision.")
    if now <= previous:
        now = math.nextafter(previous, math.inf)
    if not math.isfinite(now):
        raise EditConflict("The saved transcript revision cannot advance safely.")
    return now


@contextmanager
def _guard_edit_triggers(connection):
    """Permit ordinary local audit triggers, but not additional protected writes."""
    blocked = False

    def authorize(action, table, column, database, origin):
        nonlocal blocked
        if (origin is not None and action in (sqlite3.SQLITE_INSERT, sqlite3.SQLITE_UPDATE, sqlite3.SQLITE_DELETE)
                and table is not None and table.casefold() in {
                    "transcripts", "batch_queue", "batch_queue_items", "submission_receipts",
                }):
            blocked = True
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK

    connection.set_authorizer(authorize)
    try:
        yield
    except sqlite3.DatabaseError as exc:
        if blocked:
            raise EditConflict("A local database trigger attempted to change protected records during the write. "
                               "No records were changed.") from exc
        raise
    finally:
        connection.set_authorizer(None)


def update_revision(identifier: str, title: str, segments: list[dict[str, Any]],
                    *, expected_updated_at: float | None = None,
                    expected_source_fingerprint: str | None = None) -> float | None:
    # Caller validates IDs, segment count, timestamps, and text constraints.
    with _transaction() as connection, _guard_edit_triggers(connection):
        connection.execute("BEGIN IMMEDIATE")
        existing = _select_mutation_source(connection, identifier)
        if existing is None:
            return None
        _require_source_fingerprint(existing, expected_source_fingerprint)
        if expected_updated_at is not None and existing["updated_at"] != expected_updated_at:
            raise EditConflict("The saved transcript changed. Reload it before saving again.")
        now = _next_revision(existing["updated_at"])
        if _decode_source_segments(existing["segments"]) == segments:
            # Renaming or saving unchanged source must not discard derived work.
            cursor = connection.execute("UPDATE transcripts SET title=?, updated_at=? WHERE id=?",
                                        (title, now, identifier))
        else:
            # Source changes invalidate derived data, so require intact raw
            # provenance rather than saving the lossy interactive read view.
            raw = connection.execute("SELECT CAST(processing_metadata AS BLOB) FROM transcripts WHERE id=?",
                                     (identifier,)).fetchone()[0]
            try:
                metadata = _decode_optional_json(raw)
                if not isinstance(metadata, dict):
                    raise ValueError("Invalid metadata object")
                _processing_metadata_json(metadata)
                metadata.pop("translation", None)
                metadata.pop("summary", None)
                # These specific export warnings describe current availability,
                # not recognition history. Derived translations are invalidated
                # by this edit; source subtitles may have been repaired too.
                warnings = metadata.get("warnings", [])
                source_notes = _subtitle_text_warnings("transcript", segments)
                if isinstance(warnings, list):
                    obsolete = [note for lang in ("en", "el") for note in (
                        f"translation_{lang}.srt / translation_{lang}.vtt unavailable: {SUBTITLE_NUL_MESSAGE}",
                        f"translation_{lang}.srt unavailable: {SRT_TIMING_TEXT_MESSAGE}",
                        f"translation_{lang}.srt unavailable: {SRT_ASS_TEXT_MESSAGE}",
                        f"translation_{lang}.srt unavailable: {SRT_MARKUP_TEXT_MESSAGE}")]
                    obsolete.extend(note for note in (_SOURCE_SUBTITLE_NUL_WARNING, _SOURCE_SRT_TIMING_TEXT_WARNING,
                                                       _SOURCE_SRT_ASS_TEXT_WARNING, _SOURCE_SRT_MARKUP_TEXT_WARNING)
                                    if note not in source_notes)
                    warnings = [warning for warning in warnings if warning not in obsolete]
                    if "warnings" in metadata:
                        metadata["warnings"] = warnings
                metadata["user_edited"] = True
                metadata_json = _processing_metadata_json(metadata)
                if isinstance(warnings, list):
                    missing = [note for note in source_notes if note not in warnings]
                    if missing:
                        candidate = {**metadata, "warnings": warnings + missing}
                        try:
                            metadata_json = _processing_metadata_json(candidate)
                        except ValueError:
                            # Only the new derived note exceeded the unchanged
                            # metadata budget. Keep the edit and original history.
                            pass
            except (ValueError, TypeError, RecursionError):
                raise EditConflict("Saved processing metadata is damaged; source edits were not saved. "
                                   "The original record is retained.") from None
            cursor = connection.execute("""UPDATE transcripts SET title=?, segments=?, plain_text=?,
                translations='{}', summary=NULL, highlights=NULL, processing_metadata=?, updated_at=? WHERE id=?""",
                (title, json.dumps(segments,ensure_ascii=False), _plain(segments),
                 metadata_json, now, identifier))
        if cursor.rowcount != 1:
            raise EditConflict("The local library did not confirm the edit. No records were changed.")
        if connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='batch_queue_items'").fetchone():
            # A job ID and pointer alone do not prove source identity: a
            # library-only backup may restore that ID for another recording.
            # Match the admitted native source bytes, not a coerced BLOB or a
            # normalized URL. Preserve terminal removal and mismatch receipts.
            from batch_store import REMOVED_ERROR, SOURCE_MISMATCH_ERROR, UNVERIFIED_REMOVAL_ERROR
            predicate = """job_id=? AND typeof(library_id)='text' AND library_id IN ('', job_id)
                  AND typeof(source)='text' AND CAST(source AS BLOB)=?
                  AND NOT (status='error' AND error IN (?,?,?))"""
            parameters = (identifier, existing["source"], REMOVED_ERROR,
                          SOURCE_MISMATCH_ERROR, UNVERIFIED_REMOVAL_ERROR)
            count = connection.execute("SELECT count(*) FROM batch_queue_items WHERE " + predicate,
                                       parameters).fetchone()[0]
            receipt = connection.execute("UPDATE batch_queue_items SET title=?,updated_at=? WHERE " + predicate,
                                         (title, now, *parameters))
            if receipt.rowcount != count:
                raise EditConflict("The batch journal did not confirm the edit. No records were changed.")
        return now


def update(identifier: str, title: str, segments: list[dict[str, Any]]) -> bool:
    return update_revision(identifier, title, segments) is not None


def delete(identifier: str) -> bool:
    with _transaction() as connection:
        result = connection.execute("DELETE FROM transcripts WHERE id=?", (identifier,))
        return result.rowcount > 0
