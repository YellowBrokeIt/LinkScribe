"""Crash-recoverable local batch journal.

Only public, canonical video URLs and validated transcription settings are stored.
The journal lives in the same SQLite database as the transcript library.
Browser backups export transcripts only, not batch work. No media is stored here.
"""
from __future__ import annotations

from contextlib import contextmanager
import hashlib
import json
import math
import sqlite3
import time
from typing import Any, Iterator

import library

REMOVED_ERROR = "Transcript was removed from the library after processing."
SOURCE_MISMATCH_ERROR = "Saved transcript belongs to a different source; the library record was not changed."
UNVERIFIED_REMOVAL_ERROR = "Deleted library record had unreadable source identity; the batch transcript could not be verified."
UNREADABLE_OPTIONS = "Saved batch settings could not be read; completed transcripts remain available."
UNREADABLE_BATCH_STATUS = "Saved batch status could not be read; stored batch data was not changed."
UNREADABLE_BATCH_TIMESTAMPS = "Saved batch timestamps could not be read; stored batch data was not changed."
UNREADABLE_ITEM_METADATA = "Saved batch item source, title, error or status could not be read; stored item data was not changed."
UNREADABLE_ITEM_POSITION = "Saved batch item order could not be read; stored item data was not changed."

# Only native, recognized states can be read or admitted for worker claims.
# SQL projection avoids decoding malformed TEXT or interpreting BLOB states.
_STATUS_SQL = "CASE WHEN typeof(status)='text' AND status IN ('queued','working','done','error') THEN status END AS status"
# INTEGER affinity alone does not prevent damaged TEXT, REAL or BLOB positions.
# Project invalid order metadata without decoding it or inventing its position.
_POSITION_VALUE_SQL = "CASE WHEN typeof(position)='integer' AND position>=0 THEN position END"

# Read options as bytes so invalid SQLite TEXT cannot abort the parent query.
UNREADABLE_LIBRARY_LINK = "Saved batch item library link could not be read; stored item data was not changed."
# A batch transcript is saved under its job ID. Never expose a damaged link
# to another transcript, or decode a malformed SQLite TEXT/BLOB value.
_LIBRARY_LINK_SQL = "CASE WHEN typeof(library_id)='text' AND (library_id='' OR library_id=job_id) THEN library_id END AS library_id"
# Ordering metadata is not evidence of processing state. Project invalid times
# without decoding damaged TEXT; place unknown creation times after valid ones.
_CREATED_AT_SQL = library._timestamp_sql("created_at")
_UPDATED_AT_SQL = library._timestamp_sql("updated_at")
_BATCH_COLUMNS = (f"id, CAST(options AS BLOB) AS options, typeof(options) AS options_type, {_STATUS_SQL}, "
                  f"{_CREATED_AT_SQL} AS created_at, {_UPDATED_AT_SQL} AS updated_at")


@contextmanager
def _db() -> Iterator[sqlite3.Connection]:
    conn = library._connect()
    try:
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("""CREATE TABLE IF NOT EXISTS batch_queue (
            id TEXT PRIMARY KEY,
            options TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'queued',
            created_at REAL NOT NULL,
            updated_at REAL NOT NULL
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS batch_queue_items (
            batch_id TEXT NOT NULL REFERENCES batch_queue(id) ON DELETE CASCADE,
            position INTEGER NOT NULL,
            job_id TEXT NOT NULL UNIQUE,
            source TEXT NOT NULL,
            title TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'queued',
            error TEXT NOT NULL DEFAULT '',
            library_id TEXT NOT NULL DEFAULT '',
            updated_at REAL NOT NULL,
            PRIMARY KEY(batch_id, position)
        )""")
        with conn:
            yield conn
    finally:
        conn.close()


class SubmissionReceiptConflict(ValueError):
    """The key already identifies an existing submission; do not dispatch again."""


def create(batch_id: str, items: list[dict[str, str]], options: dict[str, Any],
           request_key: str | None = None) -> None:
    """Commit the receipt and all job metadata atomically before worker dispatch."""
    # Reject data that the journal's own reader cannot faithfully recover.
    # Validate before opening the transaction or reserving any durable rows.
    try:
        if type(options) is not dict:
            raise ValueError("Batch options must be an object")
        encoded_options = json.dumps(options, separators=(",", ":"), allow_nan=False)
        if library._decode_optional_json(encoded_options) != options:
            raise ValueError("Batch options changed during JSON serialization")
    except (ValueError, TypeError, RecursionError):
        raise ValueError(UNREADABLE_OPTIONS) from None
    try:
        for value in (batch_id, *(item[field] for item in items
                                   for field in ("id", "source", "title"))):
            if type(value) is not str:
                raise ValueError("Invalid journal text type")
            value.encode("utf-8", errors="strict")
    except (ValueError, TypeError, KeyError):
        raise ValueError(UNREADABLE_ITEM_METADATA) from None
    now = time.time()
    with _db() as conn:
        if request_key is not None and not library.reserve_submission(request_key, "batch", batch_id, conn):
            raise SubmissionReceiptConflict("This submission key already has a receipt. Recover the existing submission.")
        conn.execute("INSERT INTO batch_queue(id,options,status,created_at,updated_at) VALUES (?,?,?,?,?)",
                     (batch_id, encoded_options, "queued", now, now))
        conn.executemany("""INSERT INTO batch_queue_items
            (batch_id,position,job_id,source,title,status,error,library_id,updated_at)
            VALUES(?,?,?,?,?,?,?,?,?)""", [
            (batch_id, index, item["id"], item["source"], item["title"], "queued", "", "", now)
            for index, item in enumerate(items)
        ])


def has_saved_standalone_receipt(identifier: str) -> bool:
    """Require one unambiguous admitted standalone receipt and saved transcript."""
    with _db() as conn:
        library._submission_table(conn)
        encoding = conn.execute("PRAGMA encoding").fetchone()[0]
        # Count every matching receipt, including damaged or conflicting ones.
        # Do not let an individually valid row authorize destructive cleanup
        # when ownership of this job ID is ambiguous.
        # SQLite compares TEXT and BLOB as different identities. A damaged
        # receipt or batch item carrying the same job bytes must veto cleanup,
        # not disappear from the ownership check. Accept only native TEXT;
        # recognize byte-equivalent BLOBs solely as conflicting evidence.
        rows = conn.execute("""SELECT CAST(r.request_key AS BLOB) AS request_key,
                   typeof(r.request_key) AS key_type, CAST(r.kind AS BLOB) AS kind,
                   typeof(r.kind) AS kind_type, typeof(r.job_id) AS job_type
            FROM submission_receipts r
            WHERE (r.job_id=:identifier OR r.job_id IN (:native_bytes, :utf8_bytes))
              AND EXISTS (SELECT 1 FROM transcripts t WHERE t.id=:identifier)
              AND NOT EXISTS (SELECT 1 FROM batch_queue_items b
                  WHERE b.job_id=:identifier OR b.job_id IN (:native_bytes, :utf8_bytes))
            LIMIT 2""", {"identifier": identifier, "native_bytes": identifier.encode(encoding),
                         "utf8_bytes": identifier.encode("utf-8")}).fetchall()
        if len(rows) != 1:
            return False
        row = rows[0]
        if row["key_type"] != "text" or row["kind_type"] != "text" or row["job_type"] != "text":
            return False
        try:
            # SQLite GLOB and length(TEXT) stop at embedded NUL. The raw
            # byte length also depends on the database's declared encoding.
            key = row["request_key"].decode(encoding, errors="strict")
            kind = row["kind"].decode(encoding, errors="strict")
        except UnicodeError:
            return False
        return (kind in {"upload", "link"} and len(key) == 32
                and all(char in "0123456789abcdef" for char in key))


def mark_batch(batch_id: str, status: str) -> None:
    assert status in {"queued", "working", "done", "error"}
    with _db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(f"SELECT {_STATUS_SQL} FROM batch_queue WHERE id=?", (batch_id,)).fetchone()
        if row is None:
            raise KeyError(f"Missing batch: {batch_id}")
        if row["status"] is None:
            raise ValueError(UNREADABLE_BATCH_STATUS)
        cursor = conn.execute("UPDATE batch_queue SET status=?,updated_at=? WHERE id=?",
                              (status, time.time(), batch_id))
        if cursor.rowcount != 1:
            raise KeyError(f"Missing batch: {batch_id}")


def _admit_item_write(conn: sqlite3.Connection, job_id: str) -> dict[str, Any]:
    """Recheck journal admission inside the same transaction as the write."""
    row = conn.execute(f"""SELECT {_STATUS_SQL}, batch_id, {_LIBRARY_LINK_SQL},
        {_POSITION_VALUE_SQL} AS position,
        CAST(source AS BLOB) source, typeof(source) source_type,
        CAST(title AS BLOB) title, typeof(title) title_type,
        CAST(error AS BLOB) error, typeof(error) error_type
        FROM batch_queue_items WHERE job_id=?""", (job_id,)).fetchone()
    if row is None:
        raise KeyError(f"Missing batch job: {job_id}")
    if row["status"] is None:
        raise ValueError(UNREADABLE_ITEM_METADATA)
    # Creation assigns consecutive indices; item rows are retained even when
    # their transcript is deleted. A positive integer outside the current
    # extent is not a valid order and must not be used by a worker.
    count = conn.execute("SELECT COUNT(*) FROM batch_queue_items WHERE batch_id=?",
                         (row["batch_id"],)).fetchone()[0]
    if row["position"] is None or row["position"] >= count:
        raise ValueError(UNREADABLE_ITEM_POSITION)
    if row["library_id"] is None:
        raise ValueError(UNREADABLE_LIBRARY_LINK)
    parent = conn.execute(f"SELECT {_STATUS_SQL} FROM batch_queue WHERE id=?",
                          (row["batch_id"],)).fetchone()
    if parent is None or parent["status"] is None:
        raise ValueError(UNREADABLE_BATCH_STATUS)
    encoding = conn.execute("PRAGMA encoding").fetchone()[0]
    decoded = {}
    for field in ("source", "title", "error"):
        try:
            if row[field + "_type"] != "text":
                raise ValueError("Invalid stored display text type")
            decoded[field] = row[field].decode(encoding, errors="strict")
            decoded[field].encode("utf-8", errors="strict")
        except (UnicodeError, ValueError):
            raise ValueError(UNREADABLE_ITEM_METADATA) from None
    return {"status": row["status"], "error": decoded["error"], "source": decoded["source"]}


def _decode_options(raw: bytes, storage: str, encoding: str) -> dict[str, Any] | None:
    try:
        if storage != "text":
            return None
        options = library._decode_optional_json(raw.decode(encoding, errors="strict"))
        return options if isinstance(options, dict) else None
    except (ValueError, TypeError, RecursionError):
        return None


def claim_item(job_id: str, *, expected_source: str | None = None,
               expected_options: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """Claim pending media work, or signal terminal/saved-record recovery."""
    with _db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = _admit_item_write(conn, job_id)
        if row["status"] in {"done", "error"}:
            return {"status": row["status"], "error": row["error"]}
        if expected_source is not None and row["source"] != expected_source:
            raise ValueError("Saved batch source changed before processing; no media was retrieved.")
        # A submitted or recovered worker may hold an earlier settings
        # snapshot. Do not start new media work if its durable settings have
        # become unreadable. Keep acknowledgements of in-flight work separate.
        settings = conn.execute("""SELECT CAST(b.options AS BLOB) AS options,
            typeof(b.options) AS options_type FROM batch_queue b
            JOIN batch_queue_items i ON i.batch_id=b.id WHERE i.job_id=?""",
            (job_id,)).fetchone()
        encoding = conn.execute("PRAGMA encoding").fetchone()[0]
        options = None if settings is None else _decode_options(settings["options"], settings["options_type"], encoding)
        if options is None:
            raise ValueError(UNREADABLE_OPTIONS)
        if expected_options is not None:
            # Older journals predate the optional highlights setting. Other
            # worker inputs must match exactly, including their types (bool
            # must not compare equal to an integer). Ignore unused extra keys.
            for key, expected in expected_options.items():
                actual = options.get(key, False if key == "highlights" else None)
                if type(actual) is not type(expected) or actual != expected:
                    raise ValueError("Saved batch settings changed before processing; no media was retrieved.")
        # A transcript can arrive between the worker's first recovery read
        # and this claim (e.g. backup restoration). Check existence under
        # the same write transaction before authorizing media work. The
        # caller must still validate the saved record and acknowledge it;
        # do not change the journal or trust its content here.
        if conn.execute("SELECT 1 FROM transcripts WHERE id=?", (job_id,)).fetchone() is not None:
            return {"status": "done", "error": ""}
        conn.execute("UPDATE batch_queue_items SET status='working',error='',library_id='',updated_at=? WHERE job_id=?",
                     (time.time(), job_id))
        return None


def mark_item(job_id: str, status: str, title: str = "", error: str = "", library_id: str = "") -> str:
    assert status in {"queued", "working", "done", "error"}
    with _db() as conn:
        # Serialize the saved-record check with edits and deletion. A late
        # worker must not acknowledge a transcript that no longer exists.
        conn.execute("BEGIN IMMEDIATE")
        previous = _admit_item_write(conn, job_id)
        # The journal and transcript library share the job identity. A worker
        # acknowledgement must not create a pointer to a different transcript.
        if type(library_id) is not str or library_id not in ("", job_id):
            raise ValueError(UNREADABLE_LIBRARY_LINK)
        if status == "done" and library_id != job_id:
            raise ValueError(UNREADABLE_LIBRARY_LINK)
        # SQLite accepts BLOBs and coerces numbers into TEXT. Reject invalid
        # worker display fields before they can poison future journal reads.
        for value in (title, error):
            if type(value) is not str:
                raise ValueError(UNREADABLE_ITEM_METADATA)
            try:
                value.encode("utf-8", errors="strict")
            except UnicodeError:
                raise ValueError(UNREADABLE_ITEM_METADATA) from None
        # Browser backups restore transcript records, not batch journals. A
        # deliberate removal is terminal even if a same-ID transcript is
        # subsequently restored before a stale worker acknowledges its work.
        # Do not relink it, reopen processing, or rewrite the removal receipt.
        if previous["status"] == "error" and previous["error"] in {REMOVED_ERROR, SOURCE_MISMATCH_ERROR, UNVERIFIED_REMOVAL_ERROR}:
            return "error"
        if status == "done":
            saved = conn.execute("SELECT CAST(title AS BLOB) AS title, typeof(title) AS title_type, "
                                 "CAST(source AS BLOB) AS source, typeof(source) AS source_type "
                                 "FROM transcripts WHERE id=?", (library_id,)).fetchone()
            if saved is not None:
                # Preserve valid edits, but never copy damaged library text
                # into the journal. Both rows remain unchanged on failure.
                try:
                    if saved["title_type"] != "text":
                        raise ValueError("Invalid stored title type")
                    encoding = conn.execute("PRAGMA encoding").fetchone()[0]
                    title = saved["title"].decode(encoding, errors="strict")
                    title.encode("utf-8", errors="strict")
                    if saved["source_type"] != "text":
                        raise ValueError("Invalid stored source type")
                    saved_source = saved["source"].decode(encoding, errors="strict")
                    saved_source.encode("utf-8", errors="strict")
                except (UnicodeError, ValueError):
                    raise ValueError(UNREADABLE_ITEM_METADATA) from None
                if saved_source != previous["source"]:
                    status, error, library_id, title = "error", SOURCE_MISMATCH_ERROR, "", ""
            else:
                status, error, library_id = "error", REMOVED_ERROR, ""
                title = ""  # Preserve the latest journal title.
        if status == "error":
            if previous["error"] == REMOVED_ERROR:
                error, library_id, title = REMOVED_ERROR, "", ""
        cursor = conn.execute("""UPDATE batch_queue_items
            SET status=?,title=CASE WHEN ?!='' THEN ? ELSE title END,
                error=?,library_id=?,updated_at=? WHERE job_id=?""",
                (status, title, title, error, library_id, time.time(), job_id))
        if cursor.rowcount != 1:
            raise KeyError(f"Missing batch job: {job_id}")
        return status


class DeletionConflict(ValueError):
    """The library and its durable journal could not be changed together."""

    def __init__(self, message="The library rejected the deletion. Saved records were not changed."):
        super().__init__(message)


def delete_library_record(identifier: str, *, expected_source_fingerprint: str | None = None,
                          expected_updated_at: str | None = None) -> bool:
    """Delete a transcript and record its removal in the same transaction.

    The journal may still say 'working' if deletion happens just after the
    transcript is saved. A durable terminal status closes that recovery gap.
    """
    with _db() as conn:
        blocked_write = False

        def admit_delete_write(action, table, column, database, origin):
            # A local trigger must not silently delete a second transcript,
            # reinsert the deleted one or change durable work/submission rows.
            # Unrelated audit tables and read-only checks remain supported.
            nonlocal blocked_write
            if (origin is not None and action in (sqlite3.SQLITE_INSERT, sqlite3.SQLITE_UPDATE,
                                                 sqlite3.SQLITE_DELETE)
                    and table is not None and table.casefold() in {
                        "transcripts", "batch_queue", "batch_queue_items", "submission_receipts",
                    }):
                blocked_write = True
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK

        conn.set_authorizer(admit_delete_write)
        try:
            conn.execute("BEGIN IMMEDIATE")
            saved = conn.execute(f"SELECT CAST(source AS BLOB) AS source, typeof(source) AS source_type, "
                                 f"{library._timestamp_sql('updated_at')} AS updated_at "
                                 "FROM transcripts WHERE id=?", (identifier,)).fetchone()
            if saved is None:
                return False
            if expected_updated_at is not None:
                # Bind the destructive action to the saved revision under the
                # same write lock. An explicitly unavailable revision permits
                # cleanup of damaged rows, but must not match a healthy row.
                if expected_updated_at == "unavailable":
                    matches = saved["updated_at"] is None
                else:
                    try:
                        revision = float(expected_updated_at)
                        matches = math.isfinite(revision) and revision >= 0 and revision == saved["updated_at"]
                    except (TypeError, ValueError, OverflowError):
                        matches = False
                if not matches:
                    raise DeletionConflict("The saved transcript changed. Reload it before deleting. Saved records were not changed.")
            # Compare the selected source inside the same write transaction as
            # deletion, before changing either the record or its journal.
            if expected_source_fingerprint is not None:
                try:
                    if saved["source_type"] != "text":
                        raise ValueError("Invalid source storage")
                    encoding = conn.execute("PRAGMA encoding").fetchone()[0]
                    source = saved["source"].decode(encoding, errors="strict")
                    fingerprint = hashlib.sha256(source.encode("utf-8", errors="strict")).hexdigest()
                except (UnicodeError, ValueError):
                    raise DeletionConflict() from None
                if fingerprint != expected_source_fingerprint:
                    raise DeletionConflict()
            journal = conn.execute("SELECT CAST(source AS BLOB) AS source, typeof(source) AS source_type "
                                   "FROM batch_queue_items WHERE job_id=?", (identifier,)).fetchone()
            deleted = conn.execute("DELETE FROM transcripts WHERE id=?", (identifier,))
            if deleted.rowcount != 1 or conn.execute(
                    "SELECT 1 FROM transcripts WHERE id=?", (identifier,)).fetchone() is not None:
                raise DeletionConflict()
            if journal is None:
                return True
            # A library-only restore may reuse a job ID for a different source.
            # Classify the original native text before deleting its evidence, in
            # the same transaction. Never coerce BLOBs into proof of identity.
            encoding = conn.execute("PRAGMA encoding").fetchone()[0]
            try:
                if saved["source_type"] != "text" or journal["source_type"] != "text":
                    raise ValueError("Invalid source storage")
                saved_source = saved["source"].decode(encoding, errors="strict")
                journal_source = journal["source"].decode(encoding, errors="strict")
            except (UnicodeError, ValueError):
                error = UNVERIFIED_REMOVAL_ERROR
            else:
                error = REMOVED_ERROR if saved_source == journal_source else SOURCE_MISMATCH_ERROR
            # Preserve terminal removal/mismatch receipts. Removing an unrelated
            # record cannot replace any pre-existing failure with a removal claim.
            # Distinguish an intentional no-op from a trigger ignoring an update.
            eligible = conn.execute("""SELECT 1 FROM batch_queue_items WHERE job_id=?
                           AND NOT (status='error' AND error IN (?,?,?))
                           AND (?=? OR status IN ('queued','working','done'))""",
                         (identifier, REMOVED_ERROR, SOURCE_MISMATCH_ERROR,
                          UNVERIFIED_REMOVAL_ERROR, error, REMOVED_ERROR)).fetchone()
            if eligible is not None:
                now = time.time()
                changed = conn.execute("""UPDATE batch_queue_items SET status='error', error=?,
                             library_id='', updated_at=? WHERE job_id=?""", (error, now, identifier))
                confirmed = conn.execute("""SELECT 1 FROM batch_queue_items WHERE job_id=?
                    AND status='error' AND error=? AND library_id='' AND updated_at=?""",
                    (identifier, error, now)).fetchone()
                if changed.rowcount != 1 or confirmed is None:
                    raise DeletionConflict()
            return True
        except sqlite3.IntegrityError as exc:
            raise DeletionConflict() from exc
        except sqlite3.DatabaseError as exc:
            if blocked_write:
                raise DeletionConflict() from exc
            raise


def _read_batch(conn: sqlite3.Connection, batch: sqlite3.Row) -> dict[str, Any]:
    # SQLite's default TEXT decoder can abort the whole query on one damaged
    # display field. Inspect the raw bytes in the database's declared encoding
    # and keep identity on its original strict read path.
    # Never use substituted text to resume or update a damaged journal.
    encoding = conn.execute("PRAGMA encoding").fetchone()[0]
    children = []
    count = conn.execute("SELECT COUNT(*) FROM batch_queue_items WHERE batch_id=?",
                         (batch["id"],)).fetchone()[0]
    # Use the same snapshot for the extent, projection and ordering. Never
    # repair a gap by moving a stored item to an invented index.
    position_sql = f"CASE WHEN ({_POSITION_VALUE_SQL}) < :count THEN position END"
    for row in conn.execute(f"""SELECT job_id id, {position_sql} AS position, {_STATUS_SQL}, {_LIBRARY_LINK_SQL},
                     CAST(source AS BLOB) source, typeof(source) source_type,
                     CAST(title AS BLOB) title, typeof(title) title_type,
                     CAST(error AS BLOB) error, typeof(error) error_type,
                     EXISTS(SELECT 1 FROM transcripts t WHERE t.id=batch_queue_items.job_id
                       AND typeof(t.source)='text' AND typeof(batch_queue_items.source)='text'
                       AND CAST(t.source AS BLOB)<>CAST(batch_queue_items.source AS BLOB)) AS source_mismatch,
                     EXISTS(SELECT 1 FROM transcripts t WHERE t.id=batch_queue_items.job_id
                       AND typeof(t.source)<>'text') AS saved_source_unreadable
                     FROM batch_queue_items WHERE batch_id=:batch_id
                     ORDER BY ({position_sql}) IS NULL, {position_sql}, job_id""",
                     {"batch_id": batch["id"], "count": count}):
        item = dict(row)
        source_readable = True
        for field in ("source", "title", "error"):
            storage = item.pop(field + "_type")
            try:
                if storage != "text":
                    raise ValueError("Invalid stored display text type")
                item[field] = item[field].decode(encoding, errors="strict")
                item[field].encode("utf-8", errors="strict")
            except (UnicodeError, ValueError):
                if field == "source":
                    source_readable = False
                item[field] = {"source": "(Unreadable saved source)",
                               "title": "(Unreadable saved title)",
                               "error": UNREADABLE_ITEM_METADATA}[field]
                item["journal_warning"] = UNREADABLE_ITEM_METADATA
        if item["status"] is None:
            # A damaged status is not evidence that the item was pending.
            # Expose an explicit error view, without changing its durable state.
            item["status"] = "error"
            item["error"] = UNREADABLE_ITEM_METADATA
            item["journal_warning"] = UNREADABLE_ITEM_METADATA
        if item["position"] is None:
            item.setdefault("journal_warning", UNREADABLE_ITEM_POSITION)
        if item["library_id"] is None:
            item["library_id"] = ""
            item.setdefault("journal_warning", UNREADABLE_LIBRARY_LINK)
        # A same-ID row is not proof of source identity. Project an explicit
        # local failure without exposing the unrelated transcript or mutating
        # a terminal journal merely because history was opened. Pending batch
        # recovery will acknowledge this as an error and continue other items.
        mismatch = item.pop("source_mismatch")
        unreadable = item.pop("saved_source_unreadable")
        if source_readable and item["status"] in {"queued", "working", "done"}:
            # SQLite BLOB values can contain the exact encoded URL but are not
            # admitted source text. Do not expose a successful library binding
            # for a record whose source the library itself cannot read.
            if unreadable:
                item.update(status="error", library_id="",
                            error="Saved transcript data could not be read; the library record was not changed.")
            elif mismatch:
                item.update(status="error", error=SOURCE_MISMATCH_ERROR, library_id="")
        children.append(item)
    options = _decode_options(batch["options"], batch["options_type"], encoding)
    # Never substitute default settings for a damaged journal. Recovery must
    # fail closed for this batch, while history and completed exports remain readable.
    result = dict(batch)
    result.pop("options_type")
    if result["created_at"] is None or result["updated_at"] is None:
        result["timestamp_warning"] = UNREADABLE_BATCH_TIMESTAMPS
    if result["status"] is None:
        result["status"] = "error"
        result["journal_warning"] = UNREADABLE_BATCH_STATUS
    return {**result, "options": options, "jobs": children}


def get(batch_id: str) -> dict[str, Any] | None:
    with _db() as conn:
        # A SELECT alone does not begin a transaction with sqlite3's default
        # transaction control. Pin the parent and children to one WAL snapshot.
        conn.execute("BEGIN")
        batch = conn.execute(f"SELECT {_BATCH_COLUMNS} FROM batch_queue WHERE id=?", (batch_id,)).fetchone()
        return _read_batch(conn, batch) if batch is not None else None


def unfinished() -> list[dict[str, Any]]:
    with _db() as conn:
        conn.execute("BEGIN")
        rows = conn.execute(f"""SELECT {_BATCH_COLUMNS} FROM batch_queue WHERE typeof(status)='text' AND status IN ('queued','working')
                                 ORDER BY ({_CREATED_AT_SQL}) IS NULL, {_CREATED_AT_SQL}, id""").fetchall()
        return [_read_batch(conn, row) for row in rows]


def recent(limit: int = 50) -> list[dict[str, Any]]:
    with _db() as conn:
        conn.execute("BEGIN")
        rows = conn.execute(f"""SELECT {_BATCH_COLUMNS} FROM batch_queue ORDER BY {_CREATED_AT_SQL} DESC, id DESC
                               LIMIT ?""", (min(max(limit, 1), 100),)).fetchall()
        return [_read_batch(conn, row) for row in rows]


@contextmanager
def archive_snapshot(batch_id: str):
    """Keep journal and streamed transcript reads in one WAL snapshot.

    The reader is valid only inside this context. Read one record at a time
    instead of retaining every transcript in a potentially large batch.
    """
    with _db() as conn:
        conn.execute("BEGIN")
        batch = conn.execute(f"SELECT {_BATCH_COLUMNS} FROM batch_queue WHERE id=?", (batch_id,)).fetchone()
        stored = _read_batch(conn, batch) if batch is not None else None

        def get_record(identifier: str) -> dict[str, Any] | None:
            row = library._select_record(conn, identifier)
            return library._row(row) if row is not None else None

        yield stored, get_record
