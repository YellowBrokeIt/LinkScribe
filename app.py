"""LinkScribe: a local-first YouTube / media-to-transcript web app.

Run with: python -m uvicorn app:app --host 127.0.0.1 --port 8765
"""
from __future__ import annotations

import asyncio
import json
import io
import gc
import hashlib
import math
import os

# Keep optional model-runtime telemetry off before any ML dependency is imported.
# ONNX Runtime reads this during native initialization; the later API opt-out also
# covers builds using the older event provider.
os.environ["ORT_DISABLE_TELEMETRY"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"

import re
import shutil
import sqlite3
import stat
import sys
import tempfile
import threading
import time
import uuid
import zipfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from copy import deepcopy
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
from functools import lru_cache
from itertools import zip_longest
from numbers import Real
from pathlib import Path
from typing import Any, BinaryIO
from urllib.parse import parse_qs, urlsplit

import library
import batch_store
import library_backup
import diagnostics
from desktop_launcher import installation_id
import asr_timing
from sources import Source, parse_source
from runtime_check import runtime_details, yt_dlp_js_options
from enhancements import EnhancementError, assign_speakers, translate_segments, summarize_segments
from source_highlights import select_highlights, validate_highlights

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.exception_handlers import http_exception_handler
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.formparsers import MultiPartException
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, StreamingResponse
from starlette.concurrency import run_in_threadpool

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

MAX_BYTES = 150 * 1024 * 1024             # 150 MB per uploaded/downloaded input
MAX_SECONDS = 2 * 60 * 60                 # 2 hours per recording
ASR_NO_SPEECH_THRESHOLD = 0.6            # faster-whisper's existing default
ASR_TIMESTAMP_RETRY_MAX_SECONDS = 15 * 60  # at most one extra short/medium recording pass
JOB_TTL = 60 * 60                        # completed jobs retained locally for 1 hour
MAX_ACTIVE = 8
MAX_BATCH_SIZE = 20                          # queued + processing
ACCEPTED_SUFFIXES = {".mp3", ".wav", ".m4a", ".mp4", ".webm", ".ogg", ".flac", ".mov", ".mkv", ".aac", ".opus"}
LANGUAGES = {"auto", "en", "el", "es", "fr", "de", "it", "pt", "ja", "ko", "zh", "ar"}
MODELS = {"tiny", "base", "small", "large-v3-turbo"}
MODES = {"smart", "audio", "captions"}
FORMATS = {"txt", "srt", "vtt", "json", "zip", "summary_md", "summary_json",
           "highlights_md", "highlights_json",
           "translation_txt", "translation_srt", "translation_vtt", "translation_json"} | {
               f"translation_{lang}_{fmt}" for lang in ("en", "el") for fmt in ("txt", "srt", "vtt", "json")
           }
VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
JOB_ID_RE = re.compile(r"^[a-f0-9]{32}$")

@asynccontextmanager
async def _linkscr_lifespan(_application: FastAPI):
    # FastAPI 0.160+ uses lifespan contexts in place of the removed
    # add_event_handler API. Recovery is performed once per ASGI server start.
    _restore_saved_standalone_media()
    _restore_pending_batches()
    yield


class _MultipartBodyLimit:
    """Bound form envelopes before parsing fields or spooling uploads."""

    def __init__(self, app, *, limits):
        self.app = app
        self.limits = limits

    async def __call__(self, scope, receive, send):
        rule = (self.limits.get(scope.get("path")) if scope["type"] == "http"
                and scope.get("method") == "POST" else None)
        if rule is None:
            return await self.app(scope, receive, send)
        limit, detail = rule
        ceiling = str(limit).encode("ascii")
        for name, value in scope.get("headers", ()):
            if name.lower() == b"content-length" and value.isdigit():
                digits = value.lstrip(b"0") or b"0"
                if (len(digits), digits) > (len(ceiling), ceiling):
                    return await JSONResponse(status_code=413, content={"detail": detail})(scope, receive, send)
        seen = 0

        async def bounded_receive():
            nonlocal seen
            message = await receive()
            if message["type"] == "http.request":
                seen += len(message.get("body", b""))
                if seen > limit:
                    scope["linkscribe.multipart_overflow"] = detail
                    # Starlette's multipart parser closes its partial spools on
                    # MultiPartException. Raising a generic exception would not
                    # reliably exercise that cleanup path.
                    raise MultiPartException(detail)
            return message

        await self.app(scope, bounded_receive, send)


async def _multipart_http_error(request: Request, exc: StarletteHTTPException):
    detail = request.scope.get("linkscribe.multipart_overflow")
    if detail is not None and exc.status_code == 400:
        return JSONResponse(status_code=413, content={"detail": detail})
    return await http_exception_handler(request, exc)


app = FastAPI(title="LinkScribe", version="0.3.0", docs_url=None, redoc_url=None,
              lifespan=_linkscr_lifespan)
# Allow ordinary multipart headers and settings above the exact file limit.
# The handlers still enforce the unchanged per-file limits.
_MULTIPART_OVERHEAD = 1024 * 1024
# 50,000 batch characters require at most 600,000 URL-encoded bytes;
# leave room for ordinary options and multipart framing.
_LINK_FORM_LIMIT = 1024 * 1024
_LINK_FORM_DETAIL = "Link or batch form exceeds the 1 MiB request limit."
app.add_middleware(_MultipartBodyLimit, limits={
    "/api/link": (_LINK_FORM_LIMIT, _LINK_FORM_DETAIL),
    "/api/batch": (_LINK_FORM_LIMIT, _LINK_FORM_DETAIL),
    "/api/upload": (MAX_BYTES + _MULTIPART_OVERHEAD, "The upload limit is 150 MB."),
    "/api/library/restore": (library_backup.MAX_ARCHIVE_BYTES + _MULTIPART_OVERHEAD,
                             "Backup upload exceeds the 50 MB limit."),
})
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])
app.add_exception_handler(StarletteHTTPException, _multipart_http_error)


@app.exception_handler(library.UnreadableTranscript)
async def _unreadable_transcript(_request: Request, exc: library.UnreadableTranscript):
    return JSONResponse(status_code=409, content={"detail": str(exc)})


pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="linkscr")
lock = threading.RLock()
# At most one extra saved-text request may be queued on the existing single
# inference worker. No parallel audio/text model execution or unbounded queue.
_saved_generation_slot = threading.BoundedSemaphore(1)


@dataclass
class Job:
    id: str
    workdir: Path
    source: str
    title: str = "Transcript"
    status: str = "queued"
    stage: str = "Waiting for processing..."
    language: str = ""
    method: str = ""
    preview: str = ""
    error: str = ""
    segment_count: int = 0
    created_at: float = field(default_factory=time.time)
    finished_at: float = 0.0
    batch_id: str = ""
    warnings: list[str] = field(default_factory=list)
    extras: dict[str, Any] = field(default_factory=dict)
    library_id: str = ""
    cleanup_pending: bool = False
    recovery_saved_cleanup_blocked: bool = False
    unsaved_cleanup_warnings: list[str] = field(default_factory=list)


@dataclass
class Batch:
    id: str
    workdir: Path
    job_ids: list[str]
    status: str = "queued"
    completed: int = 0
    failed: int = 0
    stage: str = "Waiting for processing..."
    created_at: float = field(default_factory=time.time)
    finished_at: float = 0.0


@dataclass
class RecognitionResult:
    """Private recognition/optional-timing result; no model or waveform escapes."""
    segments: list[dict[str, Any]]
    language: str
    speaker_segments: list[dict[str, Any]] | None = None
    warnings: list[str] = field(default_factory=list)
    asr_provenance: dict[str, Any] = field(default_factory=dict)


jobs: dict[str, Job] = {}
batches: dict[str, Batch] = {}


class ReadableError(Exception):
    """Error that can be safely displayed in the browser."""


class LocalDependencyError(ReadableError):
    """A required local package failed to import, not a media/provider error."""

    def __init__(self, component: str):
        super().__init__(f"Local {component} could not be loaded. Repair the LinkScribe installation "
                         "using requirements.txt, then retry.")


class ASRStartOutsideRecording(ReadableError):
    """Finite, positive model interval starting at or beyond decoded EOF."""

    def __init__(self, duration: float):
        super().__init__("The speech model returned timestamps outside this recording or an invalid interval.")
        self.duration = duration


class SubtitleTimingError(ReadableError):
    """Source timing cannot be represented honestly in a subtitle file."""


class SubtitleTextError(ReadableError):
    """Source text cannot be represented faithfully in a subtitle file."""


class SrtTimingTextError(SubtitleTextError):
    """A timing-shaped literal payload collides with SRT cue syntax only."""


class SrtAssTextError(SubtitleTextError):
    """Literal ASS control sequences are interpreted by some SRT readers."""


class SrtMarkupTextError(SubtitleTextError):
    """Literal tag-shaped text collides with SRT markup."""


def youtube_video_id(raw_url: str) -> str:
    """Strictly allow YouTube video IDs, never pass an arbitrary URL to a downloader."""
    raw_url = raw_url.strip()
    if len(raw_url) > 2048:
        raise ValueError("Link is too long.")
    if raw_url.startswith(("youtube.com/", "www.youtube.com/", "m.youtube.com/", "youtu.be/")):
        raw_url = "https://" + raw_url
    try:
        url = urlsplit(raw_url)
        if url.scheme not in {"http", "https"} or not url.hostname or url.username or url.password or url.port:
            raise ValueError
    except ValueError:
        raise ValueError("Please provide a valid YouTube video link.") from None

    host = url.hostname.lower().rstrip(".")
    path = url.path.strip("/")
    if host == "youtu.be":
        candidate = path if "/" not in path else ""
    elif host in {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"}:
        if path == "watch":
            candidate = parse_qs(url.query).get("v", [""])[0]
        elif path.split("/")[0] in {"shorts", "live", "embed"}:
            candidate = path.split("/")[1] if len(path.split("/")) == 2 else ""
        else:
            candidate = ""
    elif host == "www.youtube-nocookie.com" and path.startswith("embed/"):
        candidate = path[len("embed/"):]
    else:
        candidate = ""
    if not VIDEO_ID_RE.fullmatch(candidate):
        raise ValueError("For now, only individual YouTube video links are supported.")
    return candidate


def _cleanup_expired() -> None:
    old_jobs: list[Job] = []
    old_batches: list[Batch] = []
    with lock:
        now = time.time()
        expired_batches = {identifier for identifier, batch in batches.items()
                           if batch.status in {"done", "error"} and batch.finished_at
                           and now - batch.finished_at > JOB_TTL}
        # An aborted batch can leave unstarted children without finished_at.
        # Expire those with their terminal parent, but retain the parent while
        # any child still owns temporary media during cleanup.
        expired_batches.difference_update(job.batch_id for job in jobs.values()
                                          if job.cleanup_pending)
        for identifier, job in list(jobs.items()):
            parent = batches.get(job.batch_id)
            if (not job.cleanup_pending and (job.batch_id in expired_batches
                    or (job.finished_at and now - job.finished_at > JOB_TTL
                        and (parent is None or parent.status in {"done", "error"})))):
                old_jobs.append(job)
                del jobs[identifier]
        for identifier in expired_batches:
            old_batches.append(batches.pop(identifier))
    for job in old_jobs:
        shutil.rmtree(job.workdir, ignore_errors=True)
    for batch in old_batches:
        shutil.rmtree(batch.workdir, ignore_errors=True)


def _active_count() -> int:
    # Batch children consume their parent's queue slot, not twenty more slots.
    return (sum((job.cleanup_pending or job.status not in {"done", "error"}) and not job.batch_id
                for job in jobs.values())
            + sum(batch.status not in {"done", "error"} for batch in batches.values()))


def _new_job(source: str, title: str = "Transcript", batch_id: str = "") -> Job:
    _cleanup_expired()
    with lock:
        if not batch_id and _active_count() >= MAX_ACTIVE:
            raise HTTPException(429, "The transcription queue is full; retry shortly.")
        identifier = uuid.uuid4().hex
        directory = DATA_DIR / identifier
        directory.mkdir(parents=True, exist_ok=False)
        job = Job(id=identifier, workdir=directory, source=source, title=title, batch_id=batch_id,
                  stage="Waiting for batch..." if batch_id else "Waiting for processing...")
        jobs[identifier] = job
        return job


def _set(job_id: str, **changes: Any) -> None:
    with lock:
        job = jobs[job_id]
        for field_name, value in changes.items():
            setattr(job, field_name, value)


def _check_browser_origin(request: Request) -> None:
    """Reject cross-site browser POSTs targeting the local-only service."""
    origin = request.headers.get("origin")
    if origin is not None:
        try:
            parsed = urlsplit(origin)
            allowed = (parsed.scheme == "http" and parsed.hostname in {"127.0.0.1", "localhost"}
                       and parsed.port == 8765)
        except ValueError:
            allowed = False
        if not allowed:
            raise HTTPException(403, "Cross-site form submissions are not permitted.")


def _validate_common(language: str, model: str, consent: bool) -> None:
    if not consent:
        raise HTTPException(400, "Confirm that you have permission to process the media.")
    if language not in LANGUAGES:
        raise HTTPException(400, "Unsupported language selection.")
    if model not in MODELS:
        raise HTTPException(400, "Unsupported local model size.")


def _submission_key(request: Request) -> str | None:
    key = request.headers.get("x-linkscribe-submission-key")
    if key is not None and not JOB_ID_RE.fullmatch(key):
        raise HTTPException(400, "Invalid submission receipt key.")
    if key is not None:
        # A committed receipt takes priority over queue capacity and media
        # allocation. A missing receipt is only advisory; the atomic INSERT
        # still protects against competing requests after this read.
        try:
            existing = library.get_submission(key)
        except (OSError, sqlite3.Error) as exc:
            print(f"[LinkScribe] Submission receipt read failed: {type(exc).__name__}")
            raise HTTPException(503, "Submission receipt storage is unavailable.") from None
        if existing is not None:
            raise HTTPException(409, "This submission key already has a receipt. Recover the existing submission.")
    return key


def _record_submission(key: str | None, kind: str, identifier: str) -> None:
    if key is None:
        return
    try:
        reserved = library.reserve_submission(key, kind, identifier)
    except (OSError, sqlite3.Error) as exc:
        print(f"[LinkScribe] Submission receipt storage failed: {type(exc).__name__}")
        raise HTTPException(503, "Submission receipt storage is unavailable.") from None
    if not reserved:
        raise HTTPException(409, "This submission key already has a receipt. Recover the existing submission.")


def _start_receipted_job(job: Job, worker, *args: Any, key: str | None, kind: str) -> dict[str, str]:
    try:
        _record_submission(key, kind, job.id)
    except HTTPException:
        with lock:
            jobs.pop(job.id, None)
        shutil.rmtree(job.workdir, ignore_errors=True)
        raise
    try:
        return _start_job(job, worker, *args)
    except _DispatchRejected:
        # Only a dispatch whose callback is fenced out can relinquish its
        # receipt. A failure to remove it remains an uncertain submission.
        if key is not None:
            try:
                library.release_submission(key, kind, job.id)
            except (OSError, sqlite3.Error) as exc:
                print(f"[LinkScribe] Rejected submission receipt cleanup failed: {type(exc).__name__}")
        raise


class _DispatchRejected(HTTPException):
    """The callback did not start and can no longer run."""


def _start_job(job: Job, worker, *args: Any) -> dict[str, str]:
    started = False
    cancelled = False

    def dispatch(job_id, callback, *worker_args):
        nonlocal started
        with lock:
            if cancelled:
                return
            started = True
        _guarded_worker(job_id, callback, *worker_args)

    try:
        pool.submit(dispatch, job.id, worker, *args)
    except Exception as exc:
        print(f"[LinkScribe] Standalone dispatch failed: {type(exc).__name__}")
        with lock:
            # Executor.submit can fail after putting a callback in its queue
            # (for example if starting a worker thread fails). Cancel that
            # callback before removing its job. A callback that already started
            # owns the job and its receipt, even when acknowledgement fails.
            if started:
                raise HTTPException(503, "Processing dispatch could not be confirmed. Check the existing submission.") from None
            cancelled = True
            if jobs.get(job.id) is job:
                jobs.pop(job.id)
        shutil.rmtree(job.workdir, ignore_errors=True)
        raise _DispatchRejected(503, "The processing service is shutting down.") from None
    return {"id": job.id}


def _cleanup_job_inputs(job: Job) -> None:
    """Discard media/parts, attempting every file even if one unlink fails."""
    try:
        # A stale/replaced workdir may point at unrelated user files.
        # Unlike unlinking a child symlink, iterating this directory follows it.
        info = job.workdir.lstat()
        if (stat.S_ISLNK(info.st_mode) or
                getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise OSError("Temporary job directory is a link or reparse point.")
        paths = list(job.workdir.iterdir())
    except FileNotFoundError:
        # A concurrent user deletion may have already removed the directory.
        return
    failure = None
    for path in paths:
        if not path.name.casefold().startswith(("input.", "audio.")):
            continue
        try:
            # Unlink files and symlinks, never recursively delete a directory.
            # Unexpected directories or permission failures require attention.
            path.unlink(missing_ok=True)
        except OSError as exc:
            if failure is None:
                failure = exc
    if failure is not None:
        raise failure


def _cleanup_media_warning(job: Job) -> str:
    """Attempt cleanup and return a safe, actionable warning on storage failure."""
    try:
        _cleanup_job_inputs(job)
    except OSError as exc:
        print(f"[LinkScribe] Media cleanup failed for {job.id}: {type(exc).__name__}")
        return ("Some temporary media could not be removed. "
                f"Check the local data/{job.id} directory.")
    return ""


def _cleanup_and_record(job: Job) -> None:
    warning = _cleanup_media_warning(job)
    if not warning:
        return
    with lock:
        if job.status == "error":
            if warning not in job.error:
                job.error = (job.error + " " + warning).strip()
        else:
            if warning not in job.warnings:
                job.warnings.append(warning)
            if job.status == "done" and job.library_id:
                try:
                    library.append_processing_warning(job.library_id, warning)
                except (OSError, sqlite3.Error, ValueError, TypeError, RecursionError) as exc:
                    # Do not destroy a completed transcript or overwrite
                    # damaged provenance when saving the cleanup notice fails.
                    notice = (
                        "The temporary-media cleanup warning could not be saved to the library. "
                        "It may be lost after the server restarts."
                    )
                    if notice not in job.warnings:
                        job.warnings.append(notice)
                    # Keep only genuinely unsaved cleanup diagnostics across
                    # saved revision refreshes, not obsolete export warnings.
                    job.unsaved_cleanup_warnings = list(dict.fromkeys(
                        job.unsaved_cleanup_warnings + [warning, notice]))
                    print(f"[LinkScribe] Cannot persist cleanup warning for {job.id}: {type(exc).__name__}")


def _restore_saved_standalone_media() -> None:
    """Finish interrupted post-save cleanup without retrying standalone work.

    As with batch recovery, the data directory belongs to one local server.
    Only an admitted standalone receipt plus readable saved source authorizes
    removal; unsaved, unknown and batch work remain untouched.
    """
    try:
        for path in DATA_DIR.iterdir():
            identifier = path.name
            if not JOB_ID_RE.fullmatch(identifier):
                continue
            with lock:
                if identifier in jobs:
                    continue
                try:
                    # Do not follow a replaced job directory. Let the usual
                    # cleanup helper report it if there is a saved receipt.
                    info = path.lstat()
                    if (stat.S_ISDIR(info.st_mode) and not
                            getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
                        try:
                            if not any(p.name.casefold().startswith(("input.", "audio."))
                                       for p in path.iterdir()):
                                continue
                        except OSError:
                            pass  # An unreadable directory may need a warning.
                    elif not (stat.S_ISLNK(info.st_mode) or
                              getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
                        continue
                    if not batch_store.has_saved_standalone_receipt(identifier):
                        continue
                    record = library.get(identifier)
                    if record is None:
                        continue
                    library_backup._validate_timed_enhancements(record["segments"], {}, None)
                except (OSError, sqlite3.Error, ValueError, TypeError, RecursionError,
                        library.UnreadableTranscript) as exc:
                    print(f"[LinkScribe] Cannot verify standalone cleanup for {identifier}: {type(exc).__name__}")
                    continue
                _cleanup_and_record(Job(id=identifier, workdir=path, source=record["source"],
                                        status="done", library_id=identifier))
    except FileNotFoundError:
        pass  # A fresh installation need not have job directories yet.
    except OSError as exc:
        print(f"[LinkScribe] Cannot inspect standalone cleanup directory: {type(exc).__name__}")


def _guarded_worker(job_id: str, worker, *args: Any) -> None:
    try:
        _set(job_id, status="working", cleanup_pending=True)
        worker(job_id, *args)
    except ReadableError as exc:
        _set(job_id, status="error", stage="Unable to transcribe", error=str(exc), finished_at=time.time())
    except Exception as exc:
        # Keep internal traceback and secrets out of the public response.
        print(f"[LinkScribe] Job {job_id} failed: {type(exc).__name__}: {exc}", flush=True)
        _set(job_id, status="error", stage="Unable to transcribe", error="Processing failed. Check the terminal for details, or try an uploaded file.", finished_at=time.time())
    finally:
        # Keep the save-before-cleanup recovery boundary. A cleanup failure
        # must not escape from a completed worker and abort its parent batch.
        try:
            _cleanup_and_record(jobs[job_id])
        finally:
            _set(job_id, cleanup_pending=False)


def _append_timed_source(segments: list[dict[str, Any]], native_intervals: list[tuple[float, float]],
                         start: float, end: float, public_start: float, public_end: float,
                         text: str, *, origin: str) -> None:
    # Check native chronology before rounding can conceal a backwards start.
    # Equal starts and overlapping intervals are legitimate source evidence.
    if native_intervals and start < native_intervals[-1][0]:
        raise ReadableError(f"{origin} returned timestamps out of chronological order.")
    native_intervals.append((start, end))
    segments.append({"start": public_start, "end": public_end, "text": text})


def _preserve_native_order(segments: list[dict[str, Any]], native_intervals: list[tuple[float, float]]) -> None:
    # Mixing rounded intervals with the sub-millisecond native fallback can
    # invert starts even when the underlying source is ordered. In that case
    # retain the original bounded intervals, not a sorted or shifted transcript.
    if any(segments[i]["start"] < segments[i - 1]["start"] for i in range(1, len(segments))):
        for item, (start, end) in zip(segments, native_intervals):
            item.update(start=start, end=end)


def _captions(video_id: str, language: str) -> tuple[list[dict[str, Any]], str]:
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
    except (ImportError, OSError) as exc:
        raise LocalDependencyError("caption reader (youtube-transcript-api)") from exc

    def primary_language(track):
        return track.language_code.lower().replace("_", "-").split("-", 1)[0]

    tracks = list(YouTubeTranscriptApi().list(video_id))
    # Language metadata is saved verbatim in the library. Reject malformed
    # listings before fetching a track, rather than saving a transcript that
    # cannot be backed up or silently selecting a different language.
    for track in tracks:
        code = track.language_code
        if not library_backup._text(code, 32) or not code.strip():
            raise ReadableError("The caption track contains an invalid language code.")
    if language == "auto":
        # Prefer creator captions over machine-generated captions. Otherwise
        # favor English/Greek (including regional variants).
        tracks.sort(key=lambda track: (track.is_generated, primary_language(track) not in ("en", "el")))
    else:
        tracks = [track for track in tracks if primary_language(track) == language]
        tracks.sort(key=lambda track: track.is_generated)

    if not tracks:
        raise ReadableError("No accessible captions were found for the selected language.")
    # Only try another listed track after a successful but empty fetch. A
    # provider access failure propagates; do not retry around restrictions.
    for track in tracks:
        segments = []
        native_intervals = []
        for cue in track.fetch():
            if not isinstance(cue.text, str):
                raise ReadableError("The caption track contains invalid text.")
            # The supported caption reader already decodes XML and HTML entities.
            # A second decode can corrupt literal text or erase a complete cue.
            text = cue.text.strip()
            if not text:
                continue
            start, duration = cue.start, cue.duration
            if (not isinstance(start, Real) or isinstance(start, bool) or
                    not isinstance(duration, Real) or isinstance(duration, bool)):
                raise ReadableError("The caption track contains invalid timestamps.")
            try:
                start, duration = float(start), float(duration)
            except (ValueError, OverflowError) as exc:
                raise ReadableError("The caption track contains invalid timestamps.") from exc
            if not math.isfinite(start) or not math.isfinite(duration) or start < 0 or duration < 0:
                raise ReadableError("The caption track contains invalid timestamps.")
            if start >= MAX_SECONDS or start + duration > MAX_SECONDS:
                raise ReadableError("The caption track exceeds the 2-hour limit.")
            # Match the existing restorable segment bounds, never truncate
            # a caption or silently omit its nonblank text.
            if len(text) > 25000 or len(segments) >= 30000:
                raise ReadableError("The caption track exceeds the supported transcript size.")
            try:
                text.encode("utf-8")
            except UnicodeError as exc:
                raise ReadableError("The caption track contains invalid text.") from exc
            end = min(MAX_SECONDS, start + max(duration, 0.1))
            public_start, public_end = round(start, 3), round(end, 3)
            if public_end <= public_start:
                public_start, public_end = start, end
            _append_timed_source(segments, native_intervals, start, end, public_start, public_end,
                                 text, origin="The caption track")
        if segments:
            _preserve_native_order(segments, native_intervals)
            return segments, track.language_code
    raise ReadableError("The caption track is empty.")


def _provider_download_message(source: Source, exc: Exception) -> str:
    """Expose only known provider outcomes, never raw extractor diagnostics.

    Match the exact requested provider and video ID at the start of the error.
    An unrelated network error or unknown diagnostic remains a generic failure.
    This classification does not retry, change routes or authorize access.
    """
    diagnostic = str(exc).removeprefix("ERROR: ")
    prefix = f"[{source.provider}] {source.video_id}: "
    reason = diagnostic[len(prefix):].casefold() if diagnostic.startswith(prefix) else ""
    alternative = "You can upload media you are allowed to use instead."
    if source.provider == "youtube" and reason.startswith("video unavailable."):
        return f"YouTube reported that this video is unavailable to the downloader. {alternative}"
    if source.provider == "youtube" and reason.startswith(("sign in to confirm you’re not a bot.", "sign in to confirm you're not a bot.")):
        return f"YouTube requires sign-in verification for this video request. LinkScribe does not use account credentials. {alternative}"
    if source.provider == "youtube" and reason.startswith("failed to extract any player response;"):
        return ("YouTube did not return an extractable player response. The source or extractor may be "
                f"temporarily unavailable; check the public video and yt-dlp version. {alternative}")
    if source.provider == "vimeo" and reason.startswith("unable to download webpage: http error 401: unauthorized"):
        return f"Vimeo denied access to this video route (HTTP 401). LinkScribe does not use account credentials. {alternative}"
    if source.provider == "vimeo" and reason.startswith("the web client only works when logged-in."):
        return f"Vimeo requires sign-in for this video route. LinkScribe does not use account credentials. {alternative}"
    if source.provider == "dailymotion" and reason.startswith("no video formats found!"):
        return ("Dailymotion returned no downloadable video formats. The source or extractor may be "
                f"temporarily unavailable; check the public video and yt-dlp version. {alternative}")
    return ("Video audio could not be accessed. Check the source restrictions, update yt-dlp "
            "(and Deno/Node if required by YouTube), or upload media you are allowed to use.")


def _download_source_audio(job_id: str, source: Source) -> tuple[Path, str]:
    try:
        import yt_dlp
    except (ImportError, OSError) as exc:
        raise LocalDependencyError("video downloader (yt-dlp)") from exc

    job = jobs[job_id]
    # The downloader must not reuse an old output (overwrites=False), or
    # write through an unexpected link. Recovery already cleans old inputs.
    try:
        directory_info = job.workdir.lstat()
        if (not stat.S_ISDIR(directory_info.st_mode) or
                getattr(directory_info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise ReadableError("The temporary media directory is not a regular directory.")
        if any(p.name.casefold().startswith("audio.") for p in job.workdir.iterdir()):
            raise ReadableError("Unexpected existing temporary audio; retry with a new job.")
    except OSError as exc:
        raise ReadableError("Cannot access the temporary media directory.") from exc
    video_url = source.url
    # Some fragmented or unknown-length transfers report no exact size before
    # downloading. Stop at the first observed breach as well as checking EOF.
    # Estimates are not evidence of bytes already written.
    limit_exceeded = False

    def check_transfer_size(progress):
        nonlocal limit_exceeded
        if progress.get("status") in {"downloading", "finished"}:
            count = progress.get("downloaded_bytes")
            if type(count) is int and count > MAX_BYTES:
                limit_exceeded = True
            if limit_exceeded:
                raise ReadableError("The downloaded audio is over 150 MB.")

    options: dict[str, Any] = {
        "format": "bestaudio/best",
        "outtmpl": str(job.workdir / "audio.%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "socket_timeout": 25,
        "retries": 2,
        "max_filesize": MAX_BYTES,
        "progress_hooks": [check_transfer_size],
        "overwrites": False,
    }
    if os.getenv("LINKSCRIBE_USE_SYSTEM_CERTS") == "1":
        # Explicitly use the OS trust store (for managed local CA roots), while
        # retaining normal certificate and hostname verification.
        options["compat_opts"] = ["no-certifi"]
    # Prefer a supported Deno runtime (yt-dlp default); use supported Node as fallback.
    if source.provider == "youtube":
        options.update(yt_dlp_js_options())

    try:
        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(video_url, download=False)
            if not info:
                raise ReadableError("The source did not return video details.")
            if (info.get("_type") in {"playlist", "multi_video"} or info.get("entries")
                    or info.get("additional_urls") or info.get("additional_entries")):
                raise ReadableError("Only one video per link is allowed, not playlists.")
            if info.get("_type", "video") != "video":
                raise ReadableError("The source did not return a resolved video to download.")
            # A resolved redirect must not silently change the requested video.
            # Some extractors omit the ID; keep that existing compatibility,
            # but reject an explicitly conflicting or malformed identity.
            if "id" in info and info["id"] is not None and info["id"] != source.video_id:
                raise ReadableError("The source returned a different video identity than requested.")
            # Missing estimates are allowed; known limits must not be bypassed
            # by NaN, negative values or booleans.
            for key, limit, message in (
                ("duration", MAX_SECONDS, "The video exceeds the 2-hour limit for this starter app."),
                ("filesize", MAX_BYTES, "The audio exceeds the 150 MB input limit."),
                ("filesize_approx", MAX_BYTES, "The audio exceeds the 150 MB input limit."),
            ):
                value = info.get(key)
                if value is None:
                    continue
                if (type(value) not in (int, float) or value < 0
                        or (isinstance(value, float) and not math.isfinite(value))):
                    raise ReadableError("The source returned invalid media size or duration metadata.")
                if key == "filesize_approx" and info.get("filesize"):
                    continue  # Prefer a known exact size to a coarse estimate.
                if value > limit:
                    raise ReadableError(message)
            # A provider title is optional display metadata, not transcript
            # content. Never stringify structured data or let an invalid
            # Unicode title poison exports and durable batch acknowledgement.
            raw_title = info.get("title")
            title = raw_title[:180] if isinstance(raw_title, str) else ""
            try:
                title.encode("utf-8", errors="strict")
            except UnicodeError:
                title = ""
            if not title.strip():
                title = f"{source.provider} video"
            # Download the metadata we validated; download(url) extracts it again.
            ydl.process_ie_result(info, download=True)
        if limit_exceeded:
            raise ReadableError("The downloaded audio is over 150 MB.")
    except ReadableError:
        raise
    except Exception as exc:
        if limit_exceeded:
            raise ReadableError("The downloaded audio is over 150 MB.") from exc
        raise ReadableError(_provider_download_message(source, exc)) from exc

    try:
        candidate_paths = [p for p in job.workdir.iterdir()
                           if p.name.casefold().startswith("audio.") and p.suffix.lower() in ACCEPTED_SUFFIXES]
        if not candidate_paths:
            raise ReadableError("No usable audio stream was downloaded from this video.")
        if len(candidate_paths) != 1:
            raise ReadableError("Multiple downloaded media files; cannot identify the requested audio safely.")
        audio_path = candidate_paths[0]
        # The single-stream output template is audio.%(ext)s. A lone
        # intermediate format fragment is not evidence of final media.
        if audio_path.stem.casefold() != "audio":
            raise ReadableError("The downloader did not produce the final audio filename.")
        media_info = audio_path.lstat()
        if (not stat.S_ISREG(media_info.st_mode) or
                getattr(media_info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise ReadableError("The downloaded media is not a regular file.")
        if media_info.st_size == 0:
            raise ReadableError("The downloaded media file is empty.")
        if media_info.st_size > MAX_BYTES:
            raise ReadableError("The downloaded audio is over 150 MB.")
    except OSError as exc:
        raise ReadableError("Cannot inspect the downloaded media file.") from exc
    return audio_path, title


def _download_youtube_audio(job_id: str, video_id: str) -> tuple[Path, str]:
    """Compatibility helper; safe canonical YouTube source."""
    return _download_source_audio(job_id, Source("youtube", video_id, f"https://www.youtube.com/watch?v={video_id}"))


def _check_uploaded_duration(path: Path) -> None:
    try:
        import av
        open_media = av.open
        if not callable(open_media):
            raise AttributeError("PyAV open is unavailable")
    except (ImportError, OSError, AttributeError) as exc:
        raise LocalDependencyError("audio decoder (PyAV)") from exc
    try:
        with open_media(str(path)) as container:
            if container.duration is not None:
                try:
                    time_base = av.time_base
                    if type(time_base) is not int or time_base <= 0:
                        raise AttributeError("PyAV time base is unavailable")
                except (ImportError, OSError, AttributeError) as exc:
                    raise LocalDependencyError("audio decoder (PyAV)") from exc
                if container.duration / time_base > MAX_SECONDS:
                    raise ReadableError("The recording exceeds the 2-hour limit.")
    except ReadableError:
        raise
    except Exception as exc:
        raise ReadableError("Cannot open this media file. Try MP3, MP4, WAV or WebM.") from exc


# Use the inspected native frontend only for long recordings. The normal
# short-file path and unsupported dependency versions remain untouched.
_BOUNDED_MEL_MIN_SAMPLES = 20 * 60 * 16000


def _bounded_whisper_mel(extractor, waveform, padding=160, *, block_frames=4096):
    """Keep the original frame grid and global log-Mel normalization.

    This candidate supports the existing 400/160 frontend only. It delegates
    the FFT to the supplied extractor and never splits recognition itself.
    """
    import numpy as np

    if (waveform.ndim != 1 or waveform.dtype != np.float32 or
            extractor.n_fft != 400 or extractor.hop_length != 160 or
            type(padding) is not int or padding < 0 or
            type(block_frames) is not int or not 1 <= block_frames <= 8192):
        raise ValueError('Unsupported bounded frontend configuration')
    fft, hop = extractor.n_fft, extractor.hop_length
    half = fft // 2
    total = waveform.size + padding
    if total <= half or total // hop == 0:
        return extractor(waveform, padding=padding)
    frames = total // hop  # native centered STFT discards its last frame
    result = np.empty((extractor.mel_filters.shape[0], frames), dtype=np.float32)
    window = np.hanning(fft + 1)[:-1].astype(np.float32)
    for first in range(0, frames, block_frames):
        stop = min(first + block_frames, frames)
        left = first * hop - half
        right = (stop - 1) * hop - half + fft
        if 0 <= left and right <= waveform.size:
            block = waveform[left:right]
        else:
            # Reflect at the ends of the zero-padded input, not at each block.
            indices = np.arange(left, right, dtype=np.int64)
            indices = np.where(indices < 0, -indices, indices)
            indices = np.where(indices >= total, 2 * total - 2 - indices, indices)
            block = np.zeros(indices.size, dtype=np.float32)
            real = indices < waveform.size
            block[real] = waveform[indices[real]]
        spectrum = extractor.stft(block, fft, hop, window=window,
                                  center=False, return_complex=True).astype(np.complex64)
        magnitude = np.abs(spectrum) ** 2
        mel = extractor.mel_filters @ magnitude
        result[:, first:stop] = np.log10(np.clip(mel, a_min=1e-10, a_max=None))
    # The dynamic-range floor must be based on the entire recording.
    np.maximum(result, result.max() - 8.0, out=result)
    result += 4.0
    result /= 4.0
    return result


class _BoundedWhisperFrontend:
    def __init__(self, base):
        self._base = base

    def __getattr__(self, name):
        return getattr(self._base, name)

    def __call__(self, waveform, padding=160, chunk_length=None):
        import numpy as np

        if (chunk_length is not None or not isinstance(waveform, np.ndarray)
                or waveform.ndim != 1 or waveform.dtype != np.float32
                or waveform.size < _BOUNDED_MEL_MIN_SAMPLES
                or type(padding) is not int or padding < 0):
            return self._base(waveform, padding=padding, chunk_length=chunk_length)
        print("[LinkScribe] Bounded long-audio frontend started.", flush=True)
        features = _bounded_whisper_mel(self._base, waveform, padding)
        print("[LinkScribe] Bounded long-audio frontend completed.", flush=True)
        return features


def _with_bounded_whisper_frontend(engine):
    # The supported version's public constructor and private feature-grid
    # behavior were checked against its actual native NumPy frontend. Do not
    # silently assume the same contract for other dependency versions.
    from importlib.metadata import PackageNotFoundError, version
    import numpy as np

    try:
        if version("faster-whisper") != "1.2.1":
            return engine
        from faster_whisper.feature_extractor import FeatureExtractor
    except (PackageNotFoundError, ImportError):
        return engine
    extractor = getattr(engine, "feature_extractor", None)
    if (type(extractor) is FeatureExtractor and extractor.n_fft == 400
            and extractor.hop_length == 160 and extractor.sampling_rate == 16000
            and extractor.mel_filters.dtype == np.float32
            and extractor.mel_filters.shape in {(80, 201), (128, 201)}):
        engine.feature_extractor = _BoundedWhisperFrontend(extractor)
    return engine


@lru_cache(maxsize=1)
def _whisper_model(size: str):
    # A cache miss constructs the new size before lru_cache evicts the old one.
    # The single inference worker owns these models; release the old size first.
    _release_audio_models(recognizer_only=True)
    try:
        import onnxruntime
        from faster_whisper import WhisperModel
    except (ImportError, OSError) as exc:
        raise LocalDependencyError("speech recognition runtime (ONNX Runtime / faster-whisper)") from exc
    onnxruntime.disable_telemetry_events()
    device = os.getenv("LINKSCRIBE_DEVICE", "cpu").lower()
    if device not in {"cpu", "cuda"}:
        device = "cpu"
    compute_type = "int8" if device == "cpu" else "float16"
    # Match the Hub's documented truth values. In explicit offline mode,
    # request the local snapshot directly instead of attempting a Hub lookup.
    if os.getenv("HF_HUB_OFFLINE", "").upper() in {"1", "ON", "YES", "TRUE"}:
        from huggingface_hub.errors import LocalEntryNotFoundError
        try:
            return _with_bounded_whisper_frontend(
                WhisperModel(size, device=device, compute_type=compute_type, local_files_only=True))
        except LocalEntryNotFoundError as exc:
            raise ReadableError(
                f"The selected speech model ({size}) is not cached for offline use. "
                "Prepare it online first, or select an already cached model and upload again."
            ) from exc
    try:
        return _with_bounded_whisper_frontend(
            WhisperModel(size, device=device, compute_type=compute_type))
    except Exception as exc:
        # Import only on failure; a successful normal model load is unchanged.
        from huggingface_hub.errors import LocalEntryNotFoundError
        if not isinstance(exc, LocalEntryNotFoundError):
            raise
        raise ReadableError(
            f"The selected speech model ({size}) is unavailable locally and could not be retrieved. "
            "Check network access to the model host or prepare the model using the setup tools, then retry."
        ) from exc


def _bounded_asr_interval(start: Any, end: Any, duration: float) -> tuple[float, float]:
    if (not isinstance(start, Real) or isinstance(start, bool) or
            not isinstance(end, Real) or isinstance(end, bool)):
        raise ReadableError("The speech model returned invalid timestamps for this recording.")
    try:
        start, end = float(start), float(end)
    except (ValueError, OverflowError) as exc:
        raise ReadableError("The speech model returned invalid timestamps for this recording.") from exc
    if (not math.isfinite(start) or not math.isfinite(end) or
            start < 0 or end <= start):
        raise ReadableError("The speech model returned timestamps outside this recording or an invalid interval.")
    if start >= duration:
        raise ASRStartOutsideRecording(duration)
    return start, min(end, duration)


def _decode_bounded_audio(path: str, sampling_rate: int = 16000):
    """Match the mono PCM frontend while enforcing the decoded sample cap incrementally."""
    try:
        import av
        open_media = av.open
        resampler_type = av.audio.resampler.AudioResampler
        fifo_type = av.audio.fifo.AudioFifo
        invalid_data_error = av.error.InvalidDataError
        if (not all(callable(value) for value in (open_media, resampler_type, fifo_type))
                or not isinstance(invalid_data_error, type)
                or not issubclass(invalid_data_error, Exception)):
            raise AttributeError("PyAV decoder API is incomplete")
    except (ImportError, OSError, AttributeError) as exc:
        raise LocalDependencyError("audio decoder (PyAV)") from exc
    try:
        import numpy as np
    except (ImportError, OSError) as exc:
        raise LocalDependencyError("audio array runtime (NumPy)") from exc

    maximum_samples = sampling_rate * MAX_SECONDS
    samples = 0
    resampler = resampler_type(format="s16", layout="mono", rate=sampling_rate)
    fifo = fifo_type()
    # Large recordings must not keep the complete int16 PCM buffer resident
    # while allocating their float32 waveform. Short recordings stay in RAM;
    # longer ones use a private, automatically closed temporary spool.
    pcm_ram_limit = 8 * 1024 * 1024
    try:
        spool = tempfile.SpooledTemporaryFile(max_size=pcm_ram_limit, mode="w+b",
                                             dir=DATA_DIR)
    except OSError as exc:
        raise ReadableError("Could not create temporary audio storage. Check available disk space.") from exc
    with spool as raw:
        def append(frames):
            nonlocal samples
            for frame in frames:
                # Check the native sample count before converting/copying the PCM.
                if frame.samples > maximum_samples - samples:
                    raise ReadableError("The recording exceeds the 2-hour limit.")
                values = frame.to_ndarray()
                if values.dtype != np.int16 or values.size != frame.samples:
                    raise ValueError("Invalid mono PCM frame")
                try:
                    # Spill before a large write, not after briefly growing the
                    # in-memory spool beyond its threshold.
                    if samples * 2 + values.nbytes > pcm_ram_limit:
                        raw.rollover()
                    if raw.write(values) != values.nbytes:
                        raise OSError("Incomplete PCM write")
                except OSError as exc:
                    raise ReadableError("Could not write temporary audio storage. Check available disk space.") from exc
                samples += frame.samples

        with open_media(path, mode="r", metadata_errors="ignore") as container:
            frames = iter(container.decode(audio=0))
            while True:
                try:
                    frame = next(frames)
                except StopIteration:
                    break
                except invalid_data_error:
                    # Preserve faster-whisper's invalid-frame policy.
                    continue
                frame.pts = None
                fifo.write(frame)
                if fifo.samples >= 500000:
                    append(resampler.resample(fifo.read()))
            if fifo.samples:
                append(resampler.resample(fifo.read()))
            append(resampler.resample(None))
        del fifo, resampler
        if not samples:
            raise ValueError("No decodable audio samples")
        # Allocate the exact final waveform once and convert bounded PCM blocks
        # using the original signed-int16 to float32 normalization. Read failures
        # must not expose partially initialized audio to the recognizer.
        try:
            raw.seek(0)
            audio = np.empty(samples, dtype=np.float32)
            for offset in range(0, samples, 512 * 1024):
                count = min(512 * 1024, samples - offset)
                block = raw.read(count * 2)
                if len(block) != count * 2:
                    raise OSError("Incomplete PCM read")
                window = audio[offset:offset + count]
                window[:] = np.frombuffer(block, dtype=np.int16)
                window /= 32768.0
        except OSError as exc:
            raise ReadableError("Could not read temporary audio storage. Check available disk space.") from exc
    return audio


def _validate_warning_budget(metadata: dict[str, Any], warnings: list[str], reserve: int) -> None:
    # Reserve room for the remaining optional stages, up to two subtitle
    # notices, and the post-save temporary-media cleanup notice. Placeholders
    # are validation-only; never persist or expose them to the user.
    library._processing_metadata_json({**metadata, "warnings": warnings + ["x" * 256] * reserve})


def _append_optional_warning(metadata: dict[str, Any], warnings: list[str],
                             detail: str, fallback: str, reserve: int) -> None:
    try:
        _validate_warning_budget(metadata, warnings + [detail], reserve)
    except ValueError:
        _validate_warning_budget(metadata, warnings + [fallback], reserve)
        detail = fallback
    warnings.append(detail)


def _recognition_progress(job_id: str | None, stage: str) -> None:
    # Progress is ephemeral UI state. Never change a terminal job or persist a
    # partial transcript merely because a native speech segment was accepted.
    if job_id is not None:
        with lock:
            job = jobs.get(job_id)
            if job is not None and job.status not in {"done", "error"}:
                job.stage = stage


def _speech_progress_clock(seconds: float) -> str:
    hours, remainder = divmod(int(seconds), 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def _recognize(path: Path, language: str, model: str, *, speaker_timing: bool = False,
               timestamp_retry: bool = False, progress_job_id: str | None = None) -> RecognitionResult:
    # A previous speaker-only job may have retained its encoder. Release it
    # before decoding or constructing the next recognizer; keep the VAD and
    # any compatible recognizer cache for consecutive speech-only jobs.
    _release_audio_models(speaker_only=True)
    try:
        audio = _decode_bounded_audio(str(path), sampling_rate=16000)
    except ReadableError:
        raise
    except Exception as exc:
        raise ReadableError("The speech model could not decode this file. Try another recording or a smaller model.") from exc
    if len(audio) > 16000 * MAX_SECONDS:
        raise ReadableError("The recording exceeds the 2-hour limit.")
    # Digital silence has no speech to recognize. This exact-zero check keeps
    # every nonzero sample, including arbitrarily quiet speech; it is not VAD.
    if not audio.any():
        raise ReadableError("No spoken words were detected in this recording.")
    duration = len(audio) / 16000
    engine = _whisper_model(model)
    segments = None
    try:
        segments, info = engine.transcribe(
            audio,
            language=None if language == "auto" else language,
            beam_size=5,
            # Quiet speech mixed with effects can be lost before recognition if
            # VAD removes it. Preserve the complete recording for ASR.
            vad_filter=False,
            no_speech_threshold=ASR_NO_SPEECH_THRESHOLD,
            condition_on_previous_text=False,
            # Speaker timing must never change recognition's later seek/text.
            word_timestamps=False,
        )
        # transcribe() returns a generator, which must be consumed.
        output = []
        native_intervals = []
        raw_segments = [] if speaker_timing else None
        all_marked_no_speech = True
        no_speech_scores = []
        last_reported_end = None
        for segment in segments:
            if not isinstance(segment.text, str):
                raise ReadableError("The speech model returned invalid text.")
            text = segment.text.strip()
            if not text:
                continue
            # Match the existing restorable segment contract; do not silently
            # truncate or discard nonblank model output.
            if len(text) > 25000 or len(output) >= 30000:
                raise ReadableError("The speech model output exceeds the supported transcript size.")
            try:
                text.encode("utf-8")
            except UnicodeError as exc:
                raise ReadableError("The speech model returned invalid text.") from exc
            probability = getattr(segment, "no_speech_prob", None)
            # Use one admission rule for both corroboration and advisory review.
            # Unknown or malformed probabilities are not evidence of silence.
            # Check range without coercing an arbitrary integer to float.
            if type(probability) not in (int, float) or not 0 <= probability <= 1:
                probability = None
            all_marked_no_speech = all_marked_no_speech and (
                probability is not None and probability > ASR_NO_SPEECH_THRESHOLD
            )
            start, end = _bounded_asr_interval(segment.start, segment.end, duration)
            public_start, public_end = round(start, 3), min(round(end, 3), duration)
            # Keep valid native precision if millisecond rounding would erase it.
            if public_start >= public_end:
                public_start, public_end = start, end
            _append_timed_source(output, native_intervals, start, end, public_start, public_end,
                                 text, origin="The speech model")
            no_speech_scores.append(probability)
            # Native timestamps are evidence of the latest accepted speech,
            # not a percentage of decoded audio or a promise of completion.
            # Report only after text, bounds and chronology are admitted, and
            # avoid locking or updating the UI on every small segment.
            if (progress_job_id is not None and duration >= 60 and
                    (last_reported_end is None or end >= last_reported_end + 15)):
                last_reported_end = end
                prefix = "Retrying speech recognition" if timestamp_retry else "Recognizing speech locally"
                _recognition_progress(progress_job_id,
                    f"{prefix}... latest recognized timestamp: {_speech_progress_clock(end)} / "
                    f"{_speech_progress_clock(duration)} (not final)")
            if raw_segments is not None:
                try:
                    raw_segments.append({"start": segment.start, "end": segment.end,
                                         "text": segment.text, "tokens": list(segment.tokens),
                                         "seek": segment.seek})
                except Exception:
                    # A missing optional native interface cannot invalidate the
                    # accepted text. Never reconstruct its tokens from that text.
                    raw_segments = None
        _preserve_native_order(output, native_intervals)
        # In particular, release the original full frontend before recomputing
        # optional timing features on the same complete decoded array.
    except ReadableError:
        raise
    except Exception as exc:
        raise ReadableError("The speech model could not decode this file. Try another recording or a smaller model.") from exc
    finally:
        # Release native generator/feature state before an optional retry or
        # word alignment. Do not mask the original validation failure.
        close = getattr(segments, "close", None)
        if callable(close):
            try:
                close()
            except Exception:
                print("[LinkScribe] Speech segment iterator could not be closed.")
        del close, segments
    if not output:
        raise ReadableError("No spoken words were detected in this recording.")
    if all_marked_no_speech:
        # Corroborate only a complete output that ASR itself marks as no speech.
        # Never crop the audio or filter individual segments: one speech anchor
        # preserves the entire transcript, including quiet dialogue and tails.
        try:
            from faster_whisper.vad import get_speech_timestamps
            speech = get_speech_timestamps(audio, sampling_rate=16000)
        except Exception as exc:
            raise ReadableError("Speech detection could not verify this recording. Try again or choose another speech model.") from exc
        if not speech:
            raise ReadableError("No spoken words were detected in this recording.")
    detected_language = info.language
    if detected_language is None or detected_language == "":
        detected_language = language
    if not isinstance(detected_language, str) or len(detected_language) > 32:
        raise ReadableError("The speech model returned an invalid language.")
    try:
        detected_language.encode("utf-8")
    except UnicodeError as exc:
        raise ReadableError("The speech model returned an invalid language.") from exc
    result = RecognitionResult(output, detected_language,
                               asr_provenance={"engine": "faster-whisper", "model": model,
                                               "word_timestamps": False})
    if timestamp_retry:
        result.asr_provenance["timestamp_retry"] = True
        result.warnings.append("Speech recognition was retried once after an out-of-recording timestamp. Review the recovered transcript for accuracy.")
    # Advisory only: never replace admitted text or alter recognition options.
    # A missing diagnostic must not turn a successfully recognized job into an error.
    try:
        import asr_coverage_review
        coverage_warning = asr_coverage_review.review_warning(audio, output, no_speech_scores=no_speech_scores)
        if coverage_warning:
            _append_optional_warning({"asr": result.asr_provenance}, result.warnings,
                                     coverage_warning, "Some audio may require transcript review.", 8)
    except Exception as exc:
        print(f"[LinkScribe] Optional coverage review unavailable ({type(exc).__name__})")
    if speaker_timing:
        _recognition_progress(progress_job_id, "Aligning word timings for speaker labels...")
        try:
            timing = asr_timing.align_fixed_segments(engine, audio, result.language,
                                                     deepcopy(output), deepcopy(raw_segments),
                                                     bound=_bounded_asr_interval)
            if (not isinstance(timing.segments, list) or
                    [s["text"] for s in timing.segments] != [s["text"] for s in output]):
                raise asr_timing.TimingUnavailable("Optional timing changed source text or order")
            previous_start = -1
            for candidate in timing.segments:
                start, end = _bounded_asr_interval(candidate["start"], candidate["end"], duration)
                if (start, end) != (candidate["start"], candidate["end"]):
                    raise asr_timing.TimingUnavailable("Optional timing left physical source bounds")
                if start < previous_start:
                    raise asr_timing.TimingUnavailable("Optional timing changed chronological order")
                previous_start = start
            # These adapter fields become durable processing metadata even if
            # speaker labeling subsequently fails. Admit the entire optional
            # report before it can replace the original timing/provenance.
            if not isinstance(timing.warnings, list) or not isinstance(timing.provenance, dict):
                raise asr_timing.TimingUnavailable("Invalid optional timing metadata")
            _validate_warning_budget(
                {"asr": {**result.asr_provenance, "speaker_timing": timing.provenance}},
                result.warnings + timing.warnings, 7,
            )
            if any(not isinstance(warning, str) for warning in timing.warnings):
                raise asr_timing.TimingUnavailable("Invalid optional timing warnings")
        except Exception as exc:
            # Optional timing, including a late native failure, never replaces
            # accepted speech. Do not retain exception/traceback/audio references.
            print(f"[LinkScribe] Optional word timing unavailable ({type(exc).__name__})")
            timing = asr_timing.unavailable(output)
        result.speaker_segments = timing.segments
        result.warnings.extend(timing.warnings)
        result.asr_provenance["speaker_timing"] = timing.provenance
    return result


def _recognize_job_audio(job_id: str, path: Path, language: str, model: str, *,
                         speaker_timing: bool = False) -> RecognitionResult:
    """Recover a transient native EOF failure once, never a partial transcript."""
    try:
        return _recognize(path, language, model, speaker_timing=speaker_timing, progress_job_id=job_id)
    except ASRStartOutsideRecording as exc:
        if exc.duration > ASR_TIMESTAMP_RETRY_MAX_SECONDS:
            raise
    # Outside the exception handler: do not retain its traceback, decoded PCM,
    # native iterator or partial transcript during the next recognition pass.
    # Reuse the same acquired file and cached model; never reacquire a source.
    _set(job_id, stage="Retrying speech recognition after an invalid timestamp...")
    return _recognize(path, language, model, speaker_timing=speaker_timing, timestamp_retry=True,
                      progress_job_id=job_id)


def _millisecond_timecode(ms: int, subtitle_format: str) -> str:
    hours, rest = divmod(ms, 3_600_000)
    mins, rest = divmod(rest, 60_000)
    secs, msecs = divmod(rest, 1000)
    return f"{hours:02d}:{mins:02d}:{secs:02d}{',' if subtitle_format == 'srt' else '.'}{msecs:03d}"


def _timecode(seconds: float, subtitle_format: str) -> str:
    return _millisecond_timecode(max(0, round(seconds * 1000)), subtitle_format)


def _subtitle_interval_ms(segment: dict[str, Any]) -> tuple[int, int]:
    start, end = segment["start"], segment["end"]
    if (not isinstance(start, Real) or isinstance(start, bool) or
            not isinstance(end, Real) or isinstance(end, bool) or
            not math.isfinite(start) or not math.isfinite(end) or not 0 <= start < end):
        raise SubtitleTimingError("Subtitle timestamps must be finite, nonnegative, positive intervals.")
    # Quantize inward once; formatting integer milliseconds cannot round outward again.
    start_ms = int((Decimal(str(start)) * 1000).to_integral_value(rounding=ROUND_CEILING))
    end_ms = int((Decimal(str(end)) * 1000).to_integral_value(rounding=ROUND_FLOOR))
    if end_ms <= start_ms:
        raise SubtitleTimingError("These timestamps are too close together to create subtitles. TXT and JSON remain available.")
    return start_ms, end_ms


def _release_audio_models(*, recognizer_only: bool = False, speaker_only: bool = False) -> None:
    """Release the outgoing audio engine, or all audio models before text AI."""
    if recognizer_only and speaker_only:
        raise ValueError("Select only one audio model cache to release.")
    caches = [] if speaker_only else [_whisper_model]
    if not recognizer_only:
        optional = [("diarization", "_encoder"), ("enhancements", "_diarization_pipeline")]
        if not speaker_only:
            optional.append(("faster_whisper.vad", "get_vad_model"))
        for module_name, function_name in optional:
            module = sys.modules.get(module_name)
            if module is not None:
                caches.append(getattr(module, function_name, None))
    released = False
    for cached in caches:
        info, clear = getattr(cached, "cache_info", None), getattr(cached, "cache_clear", None)
        if callable(info) and callable(clear):
            try:
                if info().currsize:
                    clear()
                    released = True
            except Exception:
                print("[LinkScribe] An audio model cache could not be released.")
    if released:
        # Model wrappers can contain reference cycles. This does not promise that
        # every native allocator immediately returns its pages to the OS.
        gc.collect()


def _shown_text(segment: dict[str, Any], *, single_line: bool = True) -> str:
    text = str(segment["text"])
    if single_line:
        text = text.strip().replace("\r", " ").replace("\n", " ")
    speaker = str(segment.get("speaker") or "").strip()
    return f"{speaker}: {text}" if speaker else text


def _render_subtitles(segments: list[dict[str, Any]], fmt: str) -> str:
    blocks = []
    for i, segment in enumerate(segments, start=1):
        start_ms, end_ms = _subtitle_interval_ms(segment)
        start = _millisecond_timecode(start_ms, fmt)
        end = _millisecond_timecode(end_ms, fmt)
        index = f"{i}\n" if fmt == "srt" else ""
        # Speaker labels from edits or backups can also contain line breaks.
        payload = library.subtitle_payload(segment)
        # WebVTT replaces NUL with U+FFFD; some SRT readers drop the cue/file.
        if "\x00" in payload:
            raise SubtitleTextError(library.SUBTITLE_NUL_MESSAGE)
        if fmt == "srt" and library.srt_timing_collision(payload):
            raise SrtTimingTextError(library.SRT_TIMING_TEXT_MESSAGE)
        if fmt == "srt" and library.srt_ass_collision(payload):
            raise SrtAssTextError(library.SRT_ASS_TEXT_MESSAGE)
        if fmt == "srt" and library.srt_markup_collision(payload):
            raise SrtMarkupTextError(library.SRT_MARKUP_TEXT_MESSAGE)
        if fmt == "vtt":
            # Cue text is parsed as WebVTT markup, not literal transcript text.
            # Escape ampersands first, including already literal entity strings.
            payload = payload.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        blocks.append(f"{index}{start} --> {end}\n{payload}\n")
    return ("WEBVTT\n\n" if fmt == "vtt" else "") + "\n".join(blocks)


def _exports(record: dict[str, Any], *, requested: str | None = None,
             include_zip: bool = True) -> dict[str, bytes]:
    """Render one requested file, or all component files and an optional ZIP."""
    # A ZIP needs the complete set, but ordinary downloads and the enclosing
    # batch archive do not need an additional per-transcript archive.
    if requested == "transcript.zip":
        requested = None
    def wants(name):
        return requested is None or requested == name

    segments = record["segments"]
    highlights = (_valid_highlights(record) if requested is None or
                  requested in {"transcript.json", "highlights.md", "highlights.json"} else None)
    contents = {}
    export_notes = []

    if wants("transcript.txt"):
        contents["transcript.txt"] = ("\n".join(_shown_text(segment, single_line=False) for segment in segments) + "\n").encode("utf-8")

    def add_subtitles(prefix, timed_segments):
        formats = [fmt for fmt in ("srt", "vtt") if wants(f"{prefix}.{fmt}")]
        if not formats:
            return
        rendered = {}
        srt_note = None
        try:
            for fmt in formats:
                try:
                    rendered[f"{prefix}.{fmt}"] = _render_subtitles(timed_segments, fmt).encode("utf-8")
                except (SrtTimingTextError, SrtAssTextError, SrtMarkupTextError) as exc:
                    if requested is not None:
                        raise
                    # WebVTT escapes literal markup and avoids SRT-specific collisions.
                    srt_note = f"{prefix}.srt unavailable: {exc}"
        except SubtitleTextError as exc:
            if requested is not None:
                raise
            export_notes.append(f"{prefix}.srt / {prefix}.vtt unavailable: {exc}")
        except SubtitleTimingError as exc:
            export_notes.append(f"{prefix}.srt / {prefix}.vtt unavailable: {exc}")
        else:
            contents.update(rendered)
            if srt_note:
                export_notes.append(srt_note)

    add_subtitles("transcript", segments)
    if wants("transcript.json"):
        json_record = {key: record[key] for key in ("source", "title", "language", "method", "segments")}
        if record.get("processing_metadata"):
            json_record["processing_metadata"] = record["processing_metadata"]
        if highlights is not None:
            json_record["highlights"] = highlights
        contents["transcript.json"] = json.dumps(json_record, ensure_ascii=False, indent=2, allow_nan=False).encode("utf-8")
    for lang, translated in record.get("translations", {}).items():
        if lang not in {"el", "en"}: continue
        if wants(f"translation_{lang}.txt"):
            contents[f"translation_{lang}.txt"] = ("\n".join(_shown_text(s, single_line=False) for s in translated) + "\n").encode("utf-8")
        add_subtitles(f"translation_{lang}", translated)
        if wants(f"translation_{lang}.json"):
            contents[f"translation_{lang}.json"] = json.dumps({"language":lang,"segments":translated},ensure_ascii=False,indent=2).encode("utf-8")
    if summary := record.get("summary"):
        if wants("summary.md"):
            md = "# Summary\n\n" + summary["summary"] + "\n\n## Key points\n\n"
            md += "\n".join("- " + point for point in summary["key_points"])
            md += "\n\n## Chapters\n\n"
            if len(summary["chapters"]) == 100:
                md += "Chapter list is limited to 100 markers; consult the full transcript for all detail.\n\n"
            md += "\n".join(f"- {_timecode(c['start'],'vtt')}: {c['title']}" for c in summary["chapters"]) + "\n"
            contents["summary.md"] = md.encode("utf-8")
        if wants("summary.json"):
            contents["summary.json"] = json.dumps(summary, ensure_ascii=False, indent=2).encode("utf-8")
    if highlights is not None:
        if wants("highlights.md"):
            full_source = highlights["selected_segment_count"] == highlights["source_segment_count"]
            scope = ("The complete source is included; no condensation was made." if full_source
                     else "Selected excerpts may omit important context; read the full transcript.")
            md = ["# Source highlights\n\nVerbatim transcript excerpts. " + scope +
                  "\n\nSpeaker labels, where saved, are shown separately from the spoken text. "
                  "A label is not a verified identity.\n"]

            def literal_block(text):
                # A long-enough fence keeps arbitrary quoted Markdown as literal source text.
                fence = "`" * max(3, max((len(match.group()) + 1 for match in re.finditer(r"`+", text)), default=3))
                return fence + "text\n" + text + "\n" + fence + "\n"

            for excerpt in highlights["excerpts"]:
                md.append(f"\n## {_timecode(excerpt['start'], 'vtt')} – {_timecode(excerpt['end'], 'vtt')}\n\n")
                indices = excerpt["segment_indices"]
                # _valid_highlights has already bound these indices and text to
                # the exact saved segments, including speaker labels. Do not
                # infer a label for another speaker or change the source JSON.
                if any(segments[i].get("speaker", "").strip() for i in indices):
                    for i in indices:
                        segment = segments[i]
                        md.append(f"### Source segment {i + 1}\n\n")
                        speaker = segment.get("speaker", "")
                        if speaker.strip():
                            # Encode controls without rendering user-supplied Markdown/HTML.
                            # A dynamic inline-code delimiter also handles literal backticks.
                            label = json.dumps(speaker, ensure_ascii=False)
                            ticks = "`" * (1 + max((len(m.group()) for m in re.finditer(r"`+", label)), default=0))
                            md.append(f"Speaker label: {ticks} {label} {ticks}\n\n")
                        else:
                            md.append("No speaker label.\n\n")
                        md.append(literal_block(segment["text"]) + "\n")
                else:
                    md.append(literal_block(excerpt["text"]))
            if highlights.get("warnings"):
                md.append("\n## Selection notes\n\n" + "\n".join("- " + warning for warning in highlights["warnings"]) + "\n")
            contents["highlights.md"] = "".join(md).encode("utf-8")
        if wants("highlights.json"):
            contents["highlights.json"] = json.dumps(highlights, ensure_ascii=False, indent=2, allow_nan=False).encode("utf-8")
    if export_notes and requested is None:
        contents["export-notes.txt"] = ("\n".join(export_notes) + "\n").encode("utf-8")
    if requested is None and include_zip:
        stream = io.BytesIO()
        _write_transcript_zip(contents, stream)
        contents["transcript.zip"] = stream.getvalue()
    return contents


def _write_export_member(archive: zipfile.ZipFile, name: str, data: bytes | str) -> None:
    # These are generated exports, not original filesystem files. A fixed ZIP
    # timestamp avoids inventing modification times and keeps unchanged exports
    # byte-stable across downloads, job expiry and restart on the same runtime.
    info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    info.create_system = 3  # Stable Unix metadata on every host.
    info.external_attr = 0o600 << 16
    archive.writestr(info, data, compress_type=archive.compression)


class _CheckedExportWriter:
    """Reject short writes before an export can be published or served."""

    def __init__(self, stream: BinaryIO):
        self._stream = stream

    def write(self, data: bytes) -> int:
        written = self._stream.write(data)
        if written != len(data):
            raise OSError("Incomplete export write")
        return written

    def __getattr__(self, name):
        return getattr(self._stream, name)


def _write_transcript_zip(contents: dict[str, bytes], stream: BinaryIO) -> None:
    with zipfile.ZipFile(_CheckedExportWriter(stream), "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in contents.items():
            _write_export_member(archive, name, data)


def _valid_highlights(record: dict[str, Any]) -> dict[str, Any] | None:
    highlights = record.get("highlights")
    if highlights is not None:
        try:
            validate_highlights(highlights, record["segments"])
        except ValueError:
            return None  # A damaged optional result must not block the original transcript.
    return highlights


def _export_key(file_type: str, record: dict[str, Any]) -> str | None:
    if file_type in {"txt","srt","vtt","json","zip"}:
        return f"transcript.{file_type}"
    if file_type in {"summary_md","summary_json"}:
        return file_type.replace("_", ".") if record.get("summary") else None
    if file_type in {"highlights_md", "highlights_json"}:
        return file_type.replace("_", ".") if _valid_highlights(record) is not None else None
    if file_type.startswith("translation_"):
        fmt = file_type[len("translation_"):]
        langs = list(record.get("translations", {}))
        if fmt in {"txt","srt","vtt","json"} and len(langs) == 1:
            return f"translation_{langs[0]}.{fmt}"
        lang, separator, extension = fmt.partition("_")
        if separator and lang in {"en", "el"} and lang in langs and extension in {"txt", "srt", "vtt", "json"}:
            return f"translation_{lang}.{extension}"
    return None


def _job_preview(segments: list[dict[str, Any]]) -> str:
    """Keep the existing Unicode preview prefix without joining the whole transcript."""
    remaining = 11000
    pieces = []
    for i, segment in enumerate(segments):
        if i:
            pieces.append("\n")
            remaining -= 1
            if not remaining:
                break
        piece = _shown_text(segment, single_line=False)[:remaining]
        pieces.append(piece)
        remaining -= len(piece)
        if not remaining:
            break
    return "".join(pieces)


def _complete_job(job_id: str, record: dict[str, Any], stage: str = "Ready to download") -> None:
    """Use the same complete job details for fresh and recovered library records."""
    segments = record["segments"]
    translations = record.get("translations", {})
    _set(job_id, status="done", stage=stage, title=record["title"], error="",
         language=record["language"], method=record["method"], segment_count=len(segments),
         preview=_job_preview(segments),
         extras={"translation_language": next(iter(translations), ""),
                 "translation_languages": list(translations), "summary": bool(record.get("summary")),
                 "highlights": _valid_highlights(record) is not None,
                 "speakers": any(s.get("speaker") for s in segments)},
         warnings=list(dict.fromkeys(record.get("processing_metadata", {}).get("warnings", [])
                                     + jobs[job_id].unsaved_cleanup_warnings)),
         library_id=job_id, finished_at=time.time())


def _refresh_completed_job(item_id: str, saved: dict[str, Any], stage: str) -> None:
    """A library-only replacement may reuse an ID without belonging to the job."""
    job = jobs.get(item_id)
    if (job is not None and job.status == "done" and job.library_id == job.id
            and saved["source"] == job.source):
        _complete_job(item_id, saved, stage=stage)


def _replace_job_export(path: Path, writer) -> None:
    """Publish a complete export without following an existing destination link."""
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="wb", dir=path.parent,
                                         prefix=".export-", delete=False) as stream:
            temporary = Path(stream.name)
            writer(_CheckedExportWriter(stream))
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _write_exports(job_id: str, segments: list[dict[str, Any]], lang: str, method: str,
                   translations: dict[str,Any] | None = None, summary: dict[str,Any] | None = None,
                   processing_metadata: dict[str,Any] | None = None,
                   highlights: dict[str, Any] | None = None) -> None:
    job = jobs[job_id]
    info = job.workdir.lstat()
    if (not stat.S_ISDIR(info.st_mode) or
            getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
        raise OSError("Temporary job directory is not an ordinary directory.")
    record = {"source": job.source, "title": job.title, "language": lang, "method": method,
              "segments": segments, "translations": translations or {}, "summary": summary,
              "processing_metadata": processing_metadata or {}, "highlights": highlights}
    contents = _exports(record, include_zip=False)
    if "export-notes.txt" in contents:
        metadata = dict(record["processing_metadata"])
        warnings = list(metadata.get("warnings", []))
        for note in contents["export-notes.txt"].decode("utf-8").splitlines():
            if note not in warnings:
                warnings.append(note)
        metadata["warnings"] = warnings
        record["processing_metadata"] = metadata
        # Only the transcript JSON includes processing metadata. Rebuilding
        # all exports here duplicates their large buffers and subtitle work.
        contents["transcript.json"] = _exports(record, requested="transcript.json",
                                                include_zip=False)["transcript.json"]
    for filename, payload in contents.items():
        _replace_job_export(job.workdir / filename, lambda stream: stream.write(payload))
    # Keep the existing on-disk job exports for diagnostics and integrations,
    # but do not build a second in-memory copy of the complete archive.
    _replace_job_export(job.workdir / "transcript.zip",
                        lambda stream: _write_transcript_zip(contents, stream))
    # Publish the saved row and live result together with respect to deletion.
    with lock:
        library.save(job.id, job.source, job.title, lang, method, segments, translations, summary, record["processing_metadata"], highlights)
        _complete_job(job_id, record)


def _validate_generated_json(value: Any) -> None:
    """Use the strict backup JSON contract before publishing optional data."""
    try:
        library_backup._load_json(library_backup._encode(value))
    except (TypeError, ValueError, UnicodeError, RecursionError, OverflowError) as exc:
        raise library_backup.BackupError("Generated enhancement is not valid restorable JSON.") from exc


def _validate_speaker_projection(source: list[dict[str, Any]], labeled: list[dict[str, Any]]) -> None:
    """Keep every labeled group within its own recognized source interval.

    The native alignment may split a source segment and strip whitespace at
    new boundaries. It must not merge across source segments, change internal
    text, or move speech outside the existing 50 ms word-time tolerance.
    """
    groups = iter(labeled)
    for original in source:
        text = original["text"].strip()
        offset = 0
        while offset < len(text):
            group = next(groups, None)
            if group is None:
                raise EnhancementError("Speaker labeling lost source text; original transcript retained.")
            spoken = group["text"].strip()
            if not spoken or not text.startswith(spoken, offset):
                raise EnhancementError("Speaker labeling changed source text boundaries; original transcript retained.")
            start, end = group["start"], group["end"]
            if not (0 <= start < end <= MAX_SECONDS + 0.1 and
                    start >= original["start"] - 0.05 and end <= original["end"] + 0.05):
                raise EnhancementError("Speaker labeling left source timing bounds; original transcript retained.")
            offset += len(spoken)
            while offset < len(text) and text[offset].isspace():
                offset += 1
    if next(groups, None) is not None:
        raise EnhancementError("Speaker labeling added source groups; original transcript retained.")


def _enhance_and_save(job_id: str, segments: list[dict[str,Any]], language: str,
                      method: str, audio: Path | None, speakers: bool, target: str, summary_enabled: bool,
                      recognition: RecognitionResult | None = None, highlights_enabled: bool = False) -> None:
    # Feature problems must never destroy the original recognized transcript.
    baseline = deepcopy(segments)
    warnings: list[str] = list(recognition.warnings) if recognition else []
    metadata: dict[str, Any] = {}
    if recognition is not None and method == "local_audio_ai":
        metadata["asr"] = deepcopy(recognition.asr_provenance)
    if speakers:
        if audio is None:
            warnings.append("Speaker labels require speech audio; use Audio AI mode.")
        else:
            _set(job_id, stage="Identifying speaker turns locally...")
            try:
                candidate = (recognition.speaker_segments if recognition is not None and
                             recognition.speaker_segments is not None else baseline)
                # _recognize returned only data. Drop its cached engine before
                # loading the separate speaker model; keep reusable VAD/speaker caches.
                _release_audio_models(recognizer_only=True)
                speaker_report = assign_speakers(audio, deepcopy(candidate), include_report=True)
                # Commit the optional report only after the whole result can
                # be saved and restored. A malformed speaker result must not
                # replace the accepted transcript or poison its provenance.
                library_backup._validate_timed_enhancements(speaker_report["segments"], {}, None)
                labeled = [{key: value for key, value in item.items() if key != "_words"}
                           for item in speaker_report["segments"]]
                for item in labeled:
                    _validate_generated_json(item)
                # Splitting at native word times can strip whitespace at the
                # new boundaries. Every non-whitespace character must still
                # occur in source order. Compare lazily without joining the
                # complete transcript or allocating a second copy of its text.
                def spoken_chars(items):
                    return (char for item in items for char in item["text"] if not char.isspace())
                if any(a != b for a, b in zip_longest(spoken_chars(baseline), spoken_chars(labeled))):
                    raise EnhancementError("Speaker labeling changed source text; original transcript retained.")
                _validate_speaker_projection(candidate, labeled)
                speaker_warnings = speaker_report["warnings"]
                provenance = speaker_report["provenance"]
                if (not isinstance(speaker_warnings, list) or
                        any(not isinstance(w, str) for w in speaker_warnings) or
                        not isinstance(provenance, dict)):
                    raise ValueError("Invalid speaker report metadata")
                combined_warnings = warnings + speaker_warnings
                _validate_warning_budget({**metadata, "speakers": provenance}, combined_warnings, 6)
                segments = labeled
                warnings = combined_warnings
                metadata["speakers"] = provenance
            except EnhancementError as exc:
                segments = baseline
                _append_optional_warning(metadata, warnings, str(exc),
                                         "Speaker labeling failed; original transcript retained. Details unavailable.", 6)
            except Exception as exc:
                # Optional model bugs must never discard already recognized speech.
                print(f"[LinkScribe] Speaker labeling failed ({type(exc).__name__}) for job {job_id}")
                segments = baseline
                warnings.append("Speaker labeling failed unexpectedly; original transcript retained.")
    # Word timings are transient alignment evidence. Persist the resulting text
    # groups and model provenance, without raw audio or voice embeddings.
    segments = [{key: value for key, value in segment.items() if key != "_words"} for segment in segments]
    highlights = None
    if highlights_enabled:
        _set(job_id, stage="Selecting source highlights locally...")
        try:
            selected = select_highlights(segments, source_language=language)
            # Saving validates these excerpts again. Admit the optional result
            # here so a rejected selection cannot destroy a completed source.
            validate_highlights(selected, segments)
            highlights = selected
        except ValueError as exc:
            _append_optional_warning(metadata, warnings, "Source highlights: " + str(exc),
                                     "Source highlights unavailable; original transcript retained. Details unavailable.", 5)
        except Exception as exc:
            print(f"[LinkScribe] Source highlights failed ({type(exc).__name__}) for job {job_id}")
            warnings.append("Source highlights failed unexpectedly; original transcript retained.")
    if summary_enabled or (target != "none" and language != target):
        _release_audio_models()
    translations: dict[str, Any] = {}
    if target != "none":
        if language == target:
            translations[target] = [dict(s) for s in segments]
        else:
            _set(job_id, stage=f"Translating locally into {target}...")
            try:
                translated = translate_segments(segments, target, source_language=language)
                # A successful adapter return is not sufficient: the persisted
                # result must still match the exact source timeline and the
                # existing restore contract. Reject only the optional result.
                library_backup._validate_timed_enhancements(segments, {target: translated}, None)
                # Validate one segment at a time rather than making another
                # full serialized/decoded copy of a potentially long transcript.
                for item in translated:
                    _validate_generated_json(item)
                translations[target] = translated
            except library_backup.BackupError as exc:
                _append_optional_warning(metadata, warnings,
                                         "Translation: Result cannot be saved safely; original transcript retained. " + str(exc),
                                         "Translation: Result cannot be saved safely; original transcript retained.", 4)
            except EnhancementError as exc:
                _append_optional_warning(metadata, warnings, "Translation: " + str(exc),
                                         "Translation unavailable; original transcript retained. Details unavailable.", 4)
            except Exception as exc:
                print(f"[LinkScribe] Translation failed ({type(exc).__name__}) for job {job_id}")
                warnings.append("Translation failed unexpectedly; original transcript retained.")
    summary = None
    if summary_enabled:
        _set(job_id, stage="Creating chapters and AI summary locally...")
        try:
            generated = summarize_segments(segments, source_language=language)
            if not generated:
                raise library_backup.BackupError("No summary was returned.")
            library_backup._validate_timed_enhancements(segments, {}, generated)
            _validate_generated_json(generated)
            summary = generated
        except library_backup.BackupError as exc:
            _append_optional_warning(metadata, warnings,
                                     "Summary: Result cannot be saved safely; original transcript retained. " + str(exc),
                                     "Summary: Result cannot be saved safely; original transcript retained.", 3)
        except EnhancementError as exc:
            _append_optional_warning(metadata, warnings, "Summary: " + str(exc),
                                     "Summary unavailable; original transcript retained. Details unavailable.", 3)
        except Exception as exc:
            print(f"[LinkScribe] Summary failed ({type(exc).__name__}) for job {job_id}")
            warnings.append("Summary failed unexpectedly; original transcript retained.")
    _set(job_id, warnings=warnings, stage="Saving transcript to library...")
    if warnings:
        metadata["warnings"] = warnings
    if highlights is not None:
        _write_exports(job_id, segments, language, method, translations, summary, metadata, highlights)
    else:
        _write_exports(job_id, segments, language, method, translations, summary, metadata)


def _process_link(job_id: str, source: Source, mode: str, language: str, model: str,
                  speakers: bool = False, target: str = "none", summary_enabled: bool = False,
                  highlights_enabled: bool = False) -> None:
    segments: list[dict[str, Any]] | None = None
    used_language = language
    method = "local_audio_ai"
    audio = None
    recognition = None
    caption_failure = None
    # Forced audio for diarization, so that speaker labels are evidence-based.
    if source.provider == "youtube" and mode != "audio" and not speakers:
        _set(job_id, stage="Checking available captions...")
        try:
            segments, used_language = _captions(source.video_id, language)
            method = "youtube_captions"
        except LocalDependencyError as exc:
            if mode == "captions":
                raise
            caption_failure = str(exc)
        except ReadableError as exc:
            # Admission errors are already safe public messages. Do not mask
            # an exceeded limit, invalid cue or missing language as access failure.
            if mode == "captions":
                raise ReadableError(f"Captions are not available for this link or language. {exc}") from exc
            caption_failure = str(exc)
        except Exception as exc:
            # Raw provider errors may contain private transport details.
            if mode == "captions":
                raise ReadableError("Captions are not available for this link or language. Try Smart or AI audio mode.") from exc
            caption_failure = "Caption access failed."
    if segments is None:
        try:
            _set(job_id, stage="Fetching the video's audio...")
            audio, title = _download_source_audio(job_id, source)
            _set(job_id, title=title, stage="Recognizing speech locally...")
            recognition = _recognize_job_audio(job_id, audio, language, model, speaker_timing=speakers)
        except ReadableError as exc:
            if caption_failure is not None:
                raise ReadableError(f"Caption attempt: {caption_failure} Audio attempt: {exc}") from exc
            raise
        segments, used_language = recognition.segments, recognition.language
    _enhance_and_save(job_id, segments, used_language, method, audio, speakers, target, summary_enabled,
                      recognition=recognition, highlights_enabled=highlights_enabled)


def _process_upload(job_id: str, file_path: Path, language: str, model: str,
                    speakers: bool = False, target: str = "none", summary_enabled: bool = False,
                    highlights_enabled: bool = False) -> None:
    _set(job_id, stage="Checking media file...")
    _check_uploaded_duration(file_path)
    _set(job_id, stage="Recognizing speech locally...")
    recognition = _recognize_job_audio(job_id, file_path, language, model, speaker_timing=speakers)
    _enhance_and_save(job_id, recognition.segments, recognition.language, "local_audio_ai", file_path,
                      speakers, target, summary_enabled, recognition=recognition, highlights_enabled=highlights_enabled)


_INCOMPLETE_BATCH_WARNING = (
    "Saved batch is marked complete but contains unfinished items; stored batch data was not changed."
)


def _incomplete_completed_batch(batch: dict[str, Any]) -> bool:
    return batch["status"] == "done" and any(
        item["status"] not in {"done", "error"} for item in batch["jobs"]
    )


def _write_batch_archive(batch_id: str, stream: BinaryIO) -> None:
    """Rebuild the archive from durable transcripts, even after a restart.

    Job workdirs and their temporary exports expire, but the library does not.
    """
    with batch_store.archive_snapshot(batch_id) as (stored, get_record):
        if stored is None:
            raise ReadableError("Batch not found in persistent history.")
        records: list[dict[str, Any]] = []
        with zipfile.ZipFile(_CheckedExportWriter(stream), "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for index, item in enumerate(stored["jobs"], start=1):
                # ZIP entry numbering follows the safe projection, which may
                # move a damaged position to the end. Preserve the actual
                # journal identity and zero-based position separately; null
                # means unknown, not an inferred replacement position.
                identity = {"number": index, "job_id": item["id"],
                            "journal_position": item["position"]}
                journal_warnings = [item["journal_warning"]] if item.get("journal_warning") else []
                try:
                    recoverable = (stored["status"] == "error" and item["status"] in {"queued", "working"})
                    try:
                        record = get_record(item["id"]) if item["status"] == "done" or recoverable else None
                    except sqlite3.OperationalError as exc:
                        if (getattr(exc, "sqlite_errorcode", None) is not None
                                or not str(exc).startswith("Could not decode to UTF-8 column ")):
                            raise
                        raise UnicodeError("Unreadable stored TEXT") from exc
                    # Render before writing any member. A parseable but damaged
                    # segment or enhancement can fail during serialization.
                    if record:
                        library_backup._validate_timed_enhancements(record["segments"], {}, None)
                    available = _exports(record, include_zip=False) if record else {}
                except (ValueError, TypeError, KeyError, AttributeError, RecursionError, OverflowError):
                    # A damaged saved value is local to this transcript.
                    # Do not discard the other exports or mutate the journal;
                    # report the omission explicitly in this archive instead.
                    records.append({**identity, "source": item["source"],
                                    "status": "error", "title": item["title"],
                                    "error": "Saved transcript data could not be read for export; "
                                             "the library record was not changed.",
                                    "warnings": journal_warnings, "library_id": item["id"]})
                    continue
                entry = {**identity, "source": item["source"], "status": item["status"],
                         "title": record["title"] if record else item["title"],
                         "error": item["error"], "warnings": journal_warnings,
                         "library_id": item["id"] if record else None}
                if record:
                    prefix = f"{index:02d}_{item['id'][:8]}"
                    saved_warnings = record.get("processing_metadata", {}).get("warnings", [])
                    saved_warnings = [w for w in saved_warnings if isinstance(w, str)] if isinstance(saved_warnings, list) else []
                    export_warnings = available.get("export-notes.txt", b"").decode("utf-8").splitlines()
                    entry["warnings"] = list(dict.fromkeys(journal_warnings + saved_warnings + export_warnings))
                    if recoverable:
                        entry["journal_status"] = item["status"]
                        entry["status"] = "done"
                        entry["warnings"].append("Transcript saved before batch acknowledgement; recovered for export only.")
                    for filename, content in available.items():
                        if filename.endswith((".txt", ".srt", ".vtt", ".json", ".md")):
                            _write_export_member(archive, f"{prefix}/{filename}", content)
                elif item["status"] == "done":
                    entry["status"] = "error"
                    entry["error"] = "Transcript was removed from the library after processing."
                records.append(entry)
            manifest = {"batch_id": batch_id, "batch_status": stored["status"], "total": len(records),
                        "unfinished": sum(item["status"] not in {"done", "error"} for item in records),
                        "completed": sum(item["status"] in {"done", "error"} for item in records),
                        "failed": sum(item["status"] == "error" for item in records), "items": records}
            if stored["options"] is None:
                manifest["options_warning"] = batch_store.UNREADABLE_OPTIONS
            if stored.get("journal_warning"):
                manifest["batch_status_warning"] = stored["journal_warning"]
            elif _incomplete_completed_batch(stored):
                manifest["batch_status_warning"] = _INCOMPLETE_BATCH_WARNING
            if stored.get("timestamp_warning"):
                manifest["batch_timestamp_warning"] = stored["timestamp_warning"]
            _write_export_member(archive, "batch-report.json", json.dumps(manifest, ensure_ascii=False, indent=2))

def _batch_archive(batch_id: str) -> bytes:
    """In-memory archive helper for callers that explicitly require bytes."""
    stream = io.BytesIO()
    _write_batch_archive(batch_id, stream)
    return stream.getvalue()


class _ZipArchiveResponse(StreamingResponse):
    def __init__(self, stream: BinaryIO, filename: str, *, nosniff: bool = False):
        self.stream = stream
        length = stream.tell()
        stream.seek(0)
        headers = {"Content-Disposition": f'attachment; filename="{filename}"',
                   "Content-Length": str(length), "Cache-Control": "no-store"}
        if nosniff:
            headers["X-Content-Type-Options"] = "nosniff"
        super().__init__(iter(lambda: stream.read(64 * 1024), b""), media_type="application/zip",
                         headers=headers)

    async def __call__(self, scope, receive, send):
        try:
            await super().__call__(scope, receive, send)
        finally:
            self.stream.close()


class _BatchArchiveResponse(_ZipArchiveResponse):
    def __init__(self, stream: BinaryIO, batch_id: str):
        super().__init__(stream, f"linkscr-batch-{batch_id[:8]}.zip")


def _transcript_download(record: dict[str, Any], name: str) -> StreamingResponse:
    # Downloads always reflect the durable record, including edits, not the
    # original job's cached exports. ZIP generation uses owned disk storage.
    if name == "transcript.zip":
        stream = tempfile.TemporaryFile(mode="w+b")
        try:
            _write_transcript_zip(_exports(record, include_zip=False), stream)
            return _ZipArchiveResponse(stream, name)
        except BaseException:
            stream.close()
            raise
    try:
        available = _exports(record, requested=name)
    except SubtitleTextError as exc:
        raise HTTPException(422, str(exc)) from None
    if name not in available:
        raise HTTPException(422, "These timestamps are too close together to create subtitles. TXT and JSON remain available.")
    mime = "application/json" if name.endswith(".json") else "text/plain; charset=utf-8"
    return StreamingResponse(io.BytesIO(available[name]), media_type=mime,
                             headers={"Content-Disposition": f'attachment; filename="{name}"',
                                      "Cache-Control": "no-store"})


def _recover_saved_batch_item(job_id: str) -> bool:
    """Publish an admitted saved transcript or its explicit read failure, never retry it."""
    saved = None
    unreadable = False
    mismatch = False
    with lock:
        try:
            saved = library.get(job_id)
            if saved is not None:
                # Reuse the source-only backup admission contract; a
                # damaged saved row is not a completed batch item.
                library_backup._validate_timed_enhancements(saved["segments"], {}, None)
        except (library.UnreadableTranscript, library_backup.BackupError,
                json.JSONDecodeError, UnicodeDecodeError, RecursionError):
            unreadable = True
        except sqlite3.OperationalError as exc:
            # sqlite3 can report invalid TEXT as an OperationalError
            # without an SQLite error code (rather than UnicodeError).
            if (getattr(exc, "sqlite_errorcode", None) is not None
                    or not str(exc).startswith("Could not decode to UTF-8 column ")):
                raise
            unreadable = True
        if saved is not None and not unreadable:
            # Even parseable JSON can contain the wrong top-level
            # shape. Do not publish a broken preview or export as done.
            if (not isinstance(saved["segments"], list)
                    or any(not isinstance(segment, dict) or not isinstance(segment.get("text"), str)
                           for segment in saved["segments"])
                    or not isinstance(saved["translations"], dict)
                    or (saved["summary"] is not None and not isinstance(saved["summary"], dict))):
                unreadable = True
            elif saved["source"] != jobs[job_id].source:
                mismatch = True
            else:
                _complete_job(job_id, saved, "Restored completed transcript from library")
    if mismatch:
        _set(job_id, status="error", stage="Saved source mismatch",
             error=batch_store.SOURCE_MISMATCH_ERROR, library_id="", warnings=[],
             unsaved_cleanup_warnings=[], finished_at=time.time())
        return True
    if unreadable:
        _set(job_id, status="error", stage="Saved transcript unreadable",
             error="Saved transcript data could not be read; the library record was not changed.",
             library_id="", warnings=[], unsaved_cleanup_warnings=[], finished_at=time.time())
        return True
    return saved is not None


def _process_batch(batch_id: str, items: list[Source], mode: str, language: str,
                   model: str, speakers: bool, target: str, summary_enabled: bool,
                   highlights_enabled: bool = False) -> None:
    batch = batches[batch_id]
    batch_store.mark_batch(batch_id, "working")
    batch.status = "working"
    persisted = batch_store.get(batch_id)
    assert persisted is not None
    if persisted.get("journal_warning"):
        raise ReadableError(batch_store.UNREADABLE_BATCH_STATUS)
    if any(item.get("journal_warning") for item in persisted["jobs"]):
        raise ReadableError(batch_store.UNREADABLE_ITEM_METADATA)
    previous = {item["id"]: item for item in persisted["jobs"]}
    for index, (job_id, source) in enumerate(zip(batch.job_ids, items)):
        job = jobs[job_id]
        old = previous[job_id]
        batch.stage = f"Processing {index + 1} of {len(items)}: {source.provider}"
        # A terminal failure must remain terminal even if a record exists.
        # If a crash occurred after saving but before acknowledgement, avoid
        # retranscription. A damaged record must not stop later items either.
        ran_worker = False
        if old["status"] != "error" and _recover_saved_batch_item(job_id):
            pass
        elif old["status"] == "done" or job.recovery_saved_cleanup_blocked and old["status"] != "error":
            # A previously saved record is now missing. Never recreate it or
            # start a download against the blocked temporary media.
            _set(job_id, status="error", stage="Transcript removed from library",
                 error="Transcript was removed from the library after processing.",
                 finished_at=time.time())
        elif old["status"] == "error":
            # A definite per-video failure stays recorded; recovery does not
            # silently retry blocked or unauthorized sources forever.
            _set(job_id, status="error", error=old["error"], stage="Previous attempt failed",
                 finished_at=time.time())
        else:
            terminal = batch_store.claim_item(job_id, expected_source=source.url,
                expected_options={"mode": mode, "language": language, "model": model,
                                  "speakers": speakers, "target": target, "summary": summary_enabled,
                                  "highlights": highlights_enabled})
            if terminal is not None:
                # Completion may have been committed after the first library
                # read. Reuse the same admitted-record path; do not convert
                # a successful terminal receipt into a false deletion.
                if terminal["status"] == "done":
                    if not _recover_saved_batch_item(job_id):
                        _set(job_id, status="error", stage="Transcript removed from library",
                             error=batch_store.REMOVED_ERROR, finished_at=time.time())
                else:
                    # A terminal failure (including removal) is authoritative.
                    _set(job_id, status="error", stage="Previous item no longer pending",
                         error=terminal["error"] or batch_store.REMOVED_ERROR,
                         finished_at=time.time())
            else:
                ran_worker = True
                _guarded_worker(job_id, _process_link, source, mode, language, model,
                                speakers, target, summary_enabled, highlights_enabled)
        # The worker already attempted cleanup and reported any failure.
        # Skipped items may still have temporary files; handle them equally.
        if not ran_worker:
            _cleanup_and_record(job)
        acknowledged = batch_store.mark_item(job_id, job.status, title=job.title, error=job.error,
                                             library_id=job.library_id)
        if job.status == "done" and acknowledged == "error":
            # Acknowledgement may reject a same-ID row whose source changed
            # since the worker saved it. Use the actual durable error rather
            # than misreporting that the independently saved row was deleted.
            terminal = next(item for item in batch_store.get(batch_id)["jobs"] if item["id"] == job_id)
            error = terminal["error"] or batch_store.REMOVED_ERROR
            stage = "Saved source mismatch" if error == batch_store.SOURCE_MISMATCH_ERROR else "Transcript removed from library"
            _set(job_id, status="error", stage=stage, error=error, library_id="", warnings=[],
                 unsaved_cleanup_warnings=[], finished_at=time.time())
        batch.completed += 1
        if job.status == "error":
            batch.failed += 1
    # Downloads always rebuild from the durable library (including edits).
    # Do not generate and retain an unused, immediately stale archive here.
    batch_store.mark_batch(batch_id, "done")
    batch.status, batch.stage, batch.finished_at = "done", "Batch complete", time.time()


def _guarded_batch(batch_id: str, *args: Any) -> None:
    try:
        _process_batch(batch_id, *args)
    except Exception as exc:
        print(f"[LinkScribe] Batch {batch_id} failed: {type(exc).__name__}: {exc}")
        batch = batches[batch_id]
        batch.status, batch.stage, batch.finished_at = "error", "Batch failed; check server log", time.time()
        try: batch_store.mark_batch(batch_id, "error")
        except Exception as journal_exc:
            print(f"[LinkScribe] Unable to mark batch {batch_id} error: {type(journal_exc).__name__}")


def _restore_pending_batches() -> None:
    """Run at application startup to resume interrupted local video batches."""
    for stored in batch_store.unfinished():
        batch_id = stored["id"]
        with lock:
            if batch_id in batches:
                continue
        batch = None
        reserved: list[Job] = []
        created_directories: set[Path] = set()
        dispatch_state = {"started": False, "cancelled": False}

        def dispatch(identifier, *args, state=dispatch_state):
            # Bind a distinct state for each recovered batch, including callbacks
            # queued until a later loop iteration starts an executor thread.
            with lock:
                if state["cancelled"]:
                    return
                state["started"] = True
            _guarded_batch(identifier, *args)

        def reserve_directory(path: Path) -> None:
            try:
                path.mkdir(parents=True)
            except FileExistsError:
                if not path.is_dir():
                    raise
            else:
                created_directories.add(path)

        def release_directory(path: Path) -> None:
            # Never recursively delete a recovered directory: it may contain
            # retained exports or files which failed media cleanup.
            if path in created_directories:
                try:
                    path.rmdir()
                except OSError:
                    pass

        try:
            cfg = stored["options"]
            if cfg is None:
                raise ValueError(batch_store.UNREADABLE_OPTIONS)
            if any(item.get("journal_warning") for item in stored["jobs"]):
                raise ValueError(batch_store.UNREADABLE_ITEM_METADATA)
            if not JOB_ID_RE.fullmatch(batch_id):
                raise ValueError("Invalid stored batch ID")
            if not 1 <= len(stored["jobs"]) <= MAX_BATCH_SIZE:
                raise ValueError("Unsupported stored batch size")
            identifiers = [item["id"] for item in stored["jobs"]]
            if any(not JOB_ID_RE.fullmatch(identifier) for identifier in identifiers):
                raise ValueError("Invalid stored job ID")
            links = [parse_source(item["source"]) for item in stored["jobs"]]
            if any(item["source"] != source.url for item, source in zip(stored["jobs"], links)):
                raise ValueError("Non-canonical stored batch URL")
            if len({(source.provider, source.video_id) for source in links}) != len(links):
                raise ValueError("Duplicate stored batch video")
            mode, language, model = cfg["mode"], cfg["language"], cfg["model"]
            speakers, target, summary = cfg["speakers"], cfg["target"], cfg["summary"]
            highlights = cfg.get("highlights", False)
            if type(speakers) is not bool or type(summary) is not bool:
                raise ValueError("Unsupported stored speaker or summary option")
            if type(highlights) is not bool:
                raise ValueError("Unsupported stored source-highlights option")
            _validate_common(language, model, True)
            if mode not in MODES or target not in {"none", "en", "el"}:
                raise ValueError("Unsupported stored batch options")
            for source in links:
                _validate_enhancements(mode, source.provider, speakers, target)
            directory = DATA_DIR / "batches" / batch_id
            with lock:
                if batch_id in batches:
                    continue
                if any(identifier in jobs for identifier in identifiers):
                    raise ValueError("Recovered batch overlaps an existing job")
                reserve_directory(directory)
                batch = Batch(id=batch_id, workdir=directory, job_ids=identifiers)
                batches[batch_id] = batch
                for item in stored["jobs"]:
                    identifier = item["id"]
                    workdir = DATA_DIR / identifier
                    reserve_directory(workdir)
                    job = Job(id=identifier, workdir=workdir,
                        source=item["source"], title=item["title"], batch_id=batch_id,
                        stage="Resuming interrupted batch...", status="queued")
                    reserved.append(job)
                    jobs[identifier] = job
                    # Pending items must not retry against interrupted downloads.
                    # Terminal items never download again: defer their cleanup
                    # to the worker, which can record a warning without aborting
                    # the recovery of remaining items.
                    if item["status"] not in {"done", "error"}:
                        try:
                            _cleanup_job_inputs(job)
                        except OSError:
                            # Saving precedes journal acknowledgement. If that
                            # save already happened, let the worker validate
                            # the row and record the cleanup warning as usual.
                            # An unsaved item still requires clean retry media.
                            if not library.record_exists(identifier):
                                raise
                            job.recovery_saved_cleanup_blocked = True
            pool.submit(dispatch, batch_id, links, mode, language, model,
                        speakers, target, summary, highlights)
        except Exception as exc:
            with lock:
                # A failed submit can still have enqueued or started its worker.
                # Fence a late callback before releasing any of its state.
                if dispatch_state["started"]:
                    print(f"[LinkScribe] Recovery dispatch unconfirmed for batch {batch_id}: {type(exc).__name__}")
                    continue
                dispatch_state["cancelled"] = True
                print(f"[LinkScribe] Cannot recover batch {batch_id}: {type(exc).__name__}: {exc}")
                for job in reserved:
                    if jobs.get(job.id) is job:
                        del jobs[job.id]
                        release_directory(job.workdir)
                if batch is not None and batches.get(batch_id) is batch:
                    del batches[batch_id]
                    release_directory(batch.workdir)
            try:
                batch_store.mark_batch(batch_id, "error")
            except Exception as journal_exc:
                # A failed journal update must not prevent recovery of other
                # batches or startup. The durable record can retry on restart.
                print(f"[LinkScribe] Unable to mark batch {batch_id} error: {type(journal_exc).__name__}")

@app.get("/", response_class=HTMLResponse)
def index():
    return (ROOT / "static" / "index.html").read_text(encoding="utf-8")


@app.get("/health")
def health():
    return {"status": "ok", "service": "LinkScribe", "js_runtime": runtime_details(),
            "installation_id": installation_id(ROOT)}


@app.get("/api/diagnostics")
def local_diagnostics():
    return diagnostics.report()


def _validate_enhancements(mode: str, provider: str, speakers: bool, target: str) -> None:
    if mode not in MODES:
        raise HTTPException(400, "Invalid transcription mode.")
    if target not in {"none","en","el"}:
        raise HTTPException(400, "Translation target must be None, English or Greek.")
    if mode == "captions" and provider != "youtube":
        raise HTTPException(400, "Captions-only mode currently supports only YouTube.")
    if speakers and mode == "captions":
        raise HTTPException(400, "Speaker labeling needs audio. Select Smart or Audio AI.")


@app.post("/api/link")
def submit_link(request: Request, url: str = Form(...), mode: str = Form("smart"),
                language: str = Form("auto"), model: str = Form("small"),
                consent: bool = Form(False), speakers: bool = Form(False),
                target_language: str = Form("none"), summary: bool = Form(False), highlights: bool = Form(False)):
    _check_browser_origin(request)
    _validate_common(language, model, consent)
    try: source = parse_source(url)
    except ValueError as exc: raise HTTPException(400,str(exc)) from None
    _validate_enhancements(mode, source.provider, speakers, target_language)
    key = _submission_key(request)
    try:
        job = _new_job(source=source.url, title=f"{source.provider.title()} {source.video_id}")
    except OSError as exc:
        print(f"[LinkScribe] Link reservation failed: {type(exc).__name__}")
        raise HTTPException(503, "Processing storage is unavailable.") from None
    return _start_receipted_job(job, _process_link, source, mode, language, model, speakers, target_language, summary, highlights, key=key, kind="link")


@app.post("/api/upload")
def submit_upload(request: Request, file: UploadFile = File(...),
                        language: str = Form("auto"), model: str = Form("small"),
                        consent: bool = Form(False), speakers: bool = Form(False),
                        target_language: str = Form("none"), summary: bool = Form(False), highlights: bool = Form(False)):
    # The multipart parser already owns a seekable spool. Check its actual
    # length before reserving a queue slot, and copy in the API worker thread.
    job = None
    try:
        try:
            _check_browser_origin(request)
            key = _submission_key(request)
            _validate_common(language, model, consent)
            if target_language not in {"none","en","el"}:
                raise HTTPException(400,"Unsupported translation language.")
            original_name = (file.filename or "recording").replace("\\", "/").split("/")[-1]
            suffix = Path(original_name).suffix.lower()
            if suffix not in ACCEPTED_SUFFIXES:
                raise HTTPException(400,"Unsupported file type. Use audio or video such as MP3, WAV, MP4 or WebM.")
            incoming = file.file
            incoming.seek(0, 2)
            size = incoming.tell()
            if size > MAX_BYTES:
                raise HTTPException(413,"The upload limit is 150 MB.")
            if size == 0:
                raise HTTPException(400,"The uploaded file is empty.")
            incoming.seek(0)
            job = _new_job(source=f"uploaded:{original_name[:140]}", title=original_name[:140])
            target = job.workdir / ("input" + suffix)
            total = 0
            with target.open("wb") as destination:
                while chunk := incoming.read(1024 * 1024):
                    total += len(chunk)
                    if total > MAX_BYTES:
                        raise HTTPException(413,"The upload limit is 150 MB.")
                    if destination.write(chunk) != len(chunk):
                        raise OSError("Incomplete upload write")
            if total != size:
                raise HTTPException(400,"The uploaded file changed during processing. Please upload it again.")
        finally:
            file.file.close()
    except Exception as exc:
        if job is not None:
            with lock: jobs.pop(job.id, None)
            shutil.rmtree(job.workdir, ignore_errors=True)
        if isinstance(exc, OSError):
            print(f"[LinkScribe] Upload preparation failed: {type(exc).__name__}")
            raise HTTPException(503, "Processing storage is unavailable.") from None
        raise
    return _start_receipted_job(job,_process_upload,target,language,model,speakers,target_language,summary,highlights,key=key,kind="upload")


@app.post("/api/batch")
def submit_batch(request: Request, urls: str = Form(...), mode: str = Form("smart"),
                 language: str = Form("auto"), model: str = Form("small"),
                 consent: bool = Form(False), speakers: bool = Form(False),
                 target_language: str = Form("none"), summary: bool = Form(False), highlights: bool = Form(False)):
    _check_browser_origin(request)
    _validate_common(language,model,consent)
    if len(urls) > 50000: raise HTTPException(400,"Batch input is too long.")
    strings=[line.strip() for line in urls.splitlines() if line.strip()]
    if not 1 <= len(strings) <= MAX_BATCH_SIZE:
        raise HTTPException(400,"Enter between 1 and 20 links, one per line.")
    try: items=[parse_source(link) for link in strings]
    except ValueError as exc: raise HTTPException(400,str(exc)) from None
    if len({(source.provider, source.video_id) for source in items}) != len(items):
        raise HTTPException(400,"Remove duplicate video links from the batch.")
    for source in items: _validate_enhancements(mode,source.provider,speakers,target_language)
    key = _submission_key(request)
    _cleanup_expired()
    batch = None
    journal_created = False
    dispatch_started = False
    dispatch_cancelled = False

    def dispatch(identifier, *args):
        nonlocal dispatch_started
        with lock:
            if dispatch_cancelled:
                return
            dispatch_started = True
        _guarded_batch(identifier, *args)

    try:
        with lock:
            if _active_count() >= MAX_ACTIVE:
                raise HTTPException(429,"The processing queue is full; retry shortly.")
            batch_id=uuid.uuid4().hex
            directory=DATA_DIR / "batches" / batch_id
            directory.mkdir(parents=True,exist_ok=False)
            batch=Batch(id=batch_id,workdir=directory,job_ids=[])
            batches[batch_id]=batch
            for source in items:
                child=_new_job(source.url,f"{source.provider.title()} {source.video_id}",batch_id=batch_id)
                batch.job_ids.append(child.id)
        options = {"mode": mode, "language": language, "model": model,
                   "speakers": speakers, "target": target_language, "summary": summary, "highlights": highlights}
        journal_items = [{"id": jobs[job_id].id,
                          "source": jobs[job_id].source, "title": jobs[job_id].title}
                         for job_id in batch.job_ids]
        if key is None:
            batch_store.create(batch_id, journal_items, options)
        else:
            batch_store.create(batch_id, journal_items, options, key)
        journal_created = True
        pool.submit(dispatch,batch_id,items,mode,language,model,speakers,target_language,summary,highlights)
    except Exception as exc:
        with lock:
            # submit() can raise after enqueueing or even starting the callback.
            # Only a fenced-out callback permits rollback of its reservation.
            if dispatch_started:
                print(f"[LinkScribe] Batch dispatch unconfirmed: {type(exc).__name__}")
                raise HTTPException(503, "Batch dispatch could not be confirmed. Check the existing submission.") from None
            dispatch_cancelled = True
        if batch is not None:
            with lock:
                batches.pop(batch.id,None)
                for identifier in batch.job_ids:
                    job=jobs.pop(identifier,None)
                    if job: shutil.rmtree(job.workdir,ignore_errors=True)
            shutil.rmtree(batch.workdir,ignore_errors=True)
        if journal_created:
            try: batch_store.mark_batch(batch_id, "error")
            except Exception as journal_exc:
                print(f"[LinkScribe] Unable to mark batch {batch_id} error: {type(journal_exc).__name__}")
        if isinstance(exc, batch_store.SubmissionReceiptConflict):
            raise HTTPException(409, str(exc)) from None
        if isinstance(exc, HTTPException):
            raise
        print(f"[LinkScribe] Batch submission failed: {type(exc).__name__}")
        raise HTTPException(503,"Processing service is unavailable.") from None
    return {"id":batch_id,"count":len(items)}


def _batch_history_first_item(batch: dict[str, Any]) -> dict[str, str] | None:
    # The journal has already been safely projected. Do not invent a first
    # item when its position is missing, and keep the history preview bounded.
    first = next((item for item in batch["jobs"] if item["position"] == 0), None)
    if first is None:
        return None

    def preview(value: str, limit: int) -> str:
        return value if len(value) <= limit else value[:limit - 1] + "…"

    return {"title": preview(first["title"], 180), "source": preview(first["source"], 256)}


@app.get("/api/batches")
def list_saved_batches():
    """Allow reconnecting to past batches after server restart."""
    saved = batch_store.recent()
    warnings = library.get_processing_warnings([
        item["library_id"] for batch in saved for item in batch["jobs"]
        if item["status"] == "done"
    ])
    # A failed warning write must remain visible in this server's history,
    # just as in the live batch detail. Only count diagnostics bound to the
    # same completed journal item and existing saved record; never promote
    # stale subtitle warnings or pretend a failed write was durable.
    with lock:
        live_cleanup = {(job.batch_id, job.id, job.library_id) for job in jobs.values()
                        if job.status == "done" and not job.cleanup_pending
                        and job.unsaved_cleanup_warnings and job.library_id in warnings}
    return {"items": [{"id": batch["id"],
                       "status": "error" if _incomplete_completed_batch(batch) else batch["status"],
                       "created_at": batch["created_at"],
                       "first_item": _batch_history_first_item(batch),
                       "total": len(batch["jobs"]),
                       "completed": sum(j["status"] in {"done", "error"} for j in batch["jobs"]),
                       "failed": sum(j["status"] == "error" for j in batch["jobs"]),
                       "with_warnings": sum(j["status"] == "done" and bool(
                           j.get("journal_warning") or warnings.get(j["library_id"])
                           or (batch["id"], j["id"], j["library_id"]) in live_cleanup)
                                            for j in batch["jobs"]),
                       **({"timestamp_warning": batch["timestamp_warning"]} if batch.get("timestamp_warning") else {})}
                      for batch in saved]}


@app.get("/api/batches/{batch_id}")
def batch_status(batch_id: str):
    _cleanup_expired()
    if not JOB_ID_RE.fullmatch(batch_id): raise HTTPException(404, "Batch not found.")
    saved = batch_store.get(batch_id)
    if saved is None: raise HTTPException(404, "Batch not found.")
    incomplete = _incomplete_completed_batch(saved)
    protected_stages = {
        batch_store.REMOVED_ERROR: "Transcript removed from library",
        batch_store.SOURCE_MISMATCH_ERROR: "Saved source mismatch",
        batch_store.UNVERIFIED_REMOVAL_ERROR: "Saved source identity unverified",
    }
    with lock:
        batch = batches.get(batch_id)
        children = []
        for item in saved["jobs"]:
            child = jobs.get(item["id"])
            # Terminal journal entries are authoritative even while old job
            # objects remain in memory. In particular, deletion clears the
            # library ID and warnings and must not be hidden by a cached job.
            # A contradictory completed parent must show the journal, not
            # stale cached success for an unacknowledged item.
            durable = incomplete or item["status"] in {"done", "error"} or child is None
            current = child is not None and (not durable or child.status == item["status"])
            # A cached error may describe deletion of a different saved row.
            # Never pair its stage with a contradictory durable receipt.
            if durable and item["status"] == "error":
                current = current and child.error == item["error"]
                receipt_stage = protected_stages.get(item["error"])
            else:
                receipt_stage = None
            finalizing = (not durable and child.cleanup_pending and child.status in {"done", "error"})
            children.append({"id": item["id"], "title": item["title"] if durable else child.title,
                             "source": item["source"], "status": item["status"] if durable else
                             ("working" if finalizing else child.status),
                             "stage": "Finalizing temporary media..." if finalizing else
                             (receipt_stage or (child.stage if current else "Restored from disk")),
                             "error": item["error"] if durable else child.error,
                             "warnings": ([item["journal_warning"]] if item.get("journal_warning") else []) +
                             (list(child.warnings) if current and child.status == "done" else []),
                             "library_id": item["library_id"] if durable else child.library_id})
            # Bind later browser navigation to this journal source, not just
            # the ID, which can be reused by an independent library restore.
            if children[-1]["library_id"]:
                children[-1]["source_fingerprint"] = _source_fingerprint(item["source"])
        status = batch.status if batch else saved["status"]
        stage = batch.stage if batch else (
            batch_store.UNREADABLE_OPTIONS if saved["options"] is None else "Saved batch")
    if any(item.get("journal_warning") for item in saved["jobs"]):
        stage = batch_store.UNREADABLE_ITEM_METADATA
    if saved.get("journal_warning"):
        status, stage = "error", saved["journal_warning"]
    elif incomplete:
        status, stage = "error", _INCOMPLETE_BATCH_WARNING
    if saved.get("timestamp_warning"):
        stage = f'{stage} · {saved["timestamp_warning"]}'
    # Offer only verified, terminal failed links for an explicitly submitted
    # NEW batch. Never suggest deleted, damaged or already saved jobs, and
    # never initiate provider requests or reuse the old permission/settings.
    failed_candidates = []
    if (status == saved["status"] == "done" and not saved.get("journal_warning")
            and 1 <= len(children) <= MAX_BATCH_SIZE
            and all(item["status"] in {"done", "error"} and not item.get("journal_warning")
                    for item in saved["jobs"])):
        source_keys = set()
        for item in saved["jobs"]:
            try:
                source = parse_source(item["source"])
            except ValueError:
                break
            key = (source.provider, source.video_id)
            if source.url != item["source"] or key in source_keys:
                break  # Damaged/duplicate journal: do not propose a new batch.
            source_keys.add(key)
            if (item["status"] == "error" and item["error"]
                    and item["error"] not in protected_stages
                    and not item["library_id"] and isinstance(item["id"], str)
                    and JOB_ID_RE.fullmatch(item["id"])):
                failed_candidates.append(item)
        if len(source_keys) != len(children):
            failed_candidates = []
    # Completed-job objects expire and do not survive a process restart. Their
    # saved transcript remains the durable source of processing warnings.
    warnings = library.get_processing_warnings([
        child["library_id"] for child in children if child["status"] == "done"
    ] + [item["id"] for item in failed_candidates])
    # The warning reader includes an entry (even []) for every saved ID.
    failed_sources = [item["source"] for item in failed_candidates if item["id"] not in warnings]
    # Subtitle availability is revision-specific. A completed worker can still
    # hold pre-edit export notes; the library may have repaired those subtitles
    # or invalidated their translations. Keep unrelated live-only diagnostics
    # (including a cleanup warning that failed to persist) and the journal notice.
    availability_notes = {
        note for prefix in ("transcript", "translation_en", "translation_el")
        for note in (f"{prefix}.srt / {prefix}.vtt unavailable: {library.SUBTITLE_NUL_MESSAGE}",
                     f"{prefix}.srt unavailable: {library.SRT_TIMING_TEXT_MESSAGE}",
                     f"{prefix}.srt unavailable: {library.SRT_ASS_TEXT_MESSAGE}",
                     f"{prefix}.srt unavailable: {library.SRT_MARKUP_TEXT_MESSAGE}")
    }
    for child in children:
        saved_warnings = warnings.get(child["library_id"])
        if child["status"] == "done" and saved_warnings is not None:
            child["warnings"] = [note for note in child["warnings"]
                                 if note not in availability_notes or note in saved_warnings]
        child["warnings"] = list(dict.fromkeys(
            child["warnings"] + (saved_warnings or [])))
    return {"id": batch_id, "status": status, "stage": stage,
            "total": len(children),
            "completed": sum(child["status"] in {"done", "error"} for child in children),
            "failed": sum(child["status"] == "error" for child in children),
            "with_warnings": sum(child["status"] == "done" and bool(child["warnings"])
                                 for child in children),
            "jobs": children, "failed_sources": failed_sources}


@app.get("/api/batches/{batch_id}/download")
def batch_download(batch_id: str):
    if not JOB_ID_RE.fullmatch(batch_id): raise HTTPException(404, "Batch not found.")
    saved = batch_store.get(batch_id)
    if not saved or saved["status"] not in {"done", "error"}:
        raise HTTPException(404, "Batch not ready.")
    # The archive can contain twenty long transcripts. Keep the compressed
    # output off the heap and stream fixed-size chunks from an owned temp file.
    stream = tempfile.TemporaryFile(mode="w+b")
    try:
        _write_batch_archive(batch_id, stream)
        return _BatchArchiveResponse(stream, batch_id)
    except BaseException:
        stream.close()
        raise


@app.get("/api/submissions/{request_key}")
def submission_receipt(request_key: str):
    if not JOB_ID_RE.fullmatch(request_key):
        raise HTTPException(404, "Submission receipt not found.")
    try:
        receipt = library.get_submission(request_key)
    except (OSError, sqlite3.Error) as exc:
        print(f"[LinkScribe] Submission receipt read failed: {type(exc).__name__}")
        raise HTTPException(503, "Submission receipt storage is unavailable.") from None
    if receipt is None:
        raise HTTPException(404, "Submission receipt not found.")
    if (receipt["kind"] not in {"link", "upload", "batch"}
            or not isinstance(receipt["id"], str) or not JOB_ID_RE.fullmatch(receipt["id"])):
        raise HTTPException(503, "Saved submission receipt could not be read.")
    return JSONResponse(content=receipt, headers={"Cache-Control": "no-store"})


def _source_fingerprint(source: str) -> str:
    return hashlib.sha256(source.encode("utf-8")).hexdigest()


def _check_source_fingerprint(record: dict[str, Any], expected: str | None) -> None:
    # Compare against the same snapshot used for display/export. A separate
    # lookup would reopen the replacement race this condition protects.
    if expected is not None and _source_fingerprint(record["source"]) != expected:
        raise HTTPException(409, "Saved source identity changed. Open the library independently to inspect it.")


@app.get("/api/jobs/{job_id}")
def job_status(job_id: str):
    _cleanup_expired()
    if not JOB_ID_RE.fullmatch(job_id): raise HTTPException(404,"Job not found.")
    with lock:
        job=jobs.get(job_id)
        if not job: raise HTTPException(404,"Job expired or not found.")
        if job.status == "done":
            # Never expose a cached result or library link for a missing,
            # damaged or differently sourced record. This is a read-only
            # projection; do not rewrite the worker or the saved library.
            try:
                matches = (library.source_identity_matches(job.id, job.source)
                           if job.library_id == job.id else False)
            except (OSError, sqlite3.Error) as exc:
                raise HTTPException(503, "Saved transcript identity could not be checked. Try again.") from exc
            if matches is not True:
                stage = "Saved transcript unavailable" if matches is None else "Saved source mismatch"
                error = ("The saved transcript is no longer available." if matches is None
                         else "Saved transcript identity does not match this job; the library record was not changed.")
                return {"id": job.id, "status": "error", "stage": stage,
                        "title": job.title, "language": "", "method": "", "preview": "",
                        "error": error, "segments": 0, "warnings": [], "extras": {}, "library_id": ""}
        finalizing = job.cleanup_pending and job.status in {"done", "error"}
        return {"id":job.id,"status":"working" if finalizing else job.status,
                "stage":"Finalizing temporary media..." if finalizing else job.stage,
                "title":job.title,"language":job.language,"method":job.method,
                "preview":job.preview,"error":job.error,"segments":job.segment_count,
                "warnings":job.warnings,"extras":job.extras,"library_id":job.library_id,
                **({"source": job.source, "source_fingerprint": _source_fingerprint(job.source)}
                   if job.status == "done" and not finalizing else {})}


@app.get("/api/jobs/{job_id}/download/{file_type}")
def download(job_id: str,file_type: str):
    _cleanup_expired()
    if not JOB_ID_RE.fullmatch(job_id) or file_type not in FORMATS:
        raise HTTPException(404,"File not found.")
    with lock:
        job=jobs.get(job_id)
        if not job or job.status != "done" or job.cleanup_pending:
            raise HTTPException(404,"Transcript not ready or expired.")
        if job.library_id != job.id:
            raise HTTPException(409, "Saved transcript identity does not match this job.")
        record=library.get(job.id)
        if record is not None and record["source"] != job.source:
            raise HTTPException(409, "Saved transcript identity does not match this job.")
    if not record: raise HTTPException(404,"Transcript was deleted from the library.")
    key=_export_key(file_type,record)
    if not key: raise HTTPException(404,"Requested enhancement was not generated.")
    return _transcript_download(record, key)


@app.get("/api/library")
def list_library(q: str = "", limit: int = 50, before_created_at: float | None = None,
                 before_id: str | None = None):
    if len(q) > 200: raise HTTPException(400,"Search query is too long.")
    before = None
    if before_created_at is not None or before_id is not None:
        if (before_created_at is None or not math.isfinite(before_created_at) or
                before_id is None or not JOB_ID_RE.fullmatch(before_id)):
            raise HTTPException(400, "Invalid library page cursor.")
        before = (before_created_at, before_id)
    return library.list_page(q, limit, before=before)


@app.get("/api/library/backup")
def export_library_backup():
    stream = tempfile.TemporaryFile(mode="w+b")
    try:
        library_backup.write_backup(stream)
        return _ZipArchiveResponse(stream, "linkscr-library-backup.zip", nosniff=True)
    except library_backup.BackupInconsistent as exc:
        stream.close()
        raise HTTPException(409, str(exc)) from None
    except library_backup.BackupError as exc:
        stream.close()
        raise HTTPException(413, str(exc)) from None
    except BaseException:
        stream.close()
        raise


@app.post("/api/library/restore")
def import_library_backup(request: Request, file: UploadFile = File(...)):
    # Multipart parsing has already spooled the upload. Read that seekable file
    # directly in FastAPI's worker thread, not on the browser/API event loop.
    try:
        _check_browser_origin(request)
        return {"ok": True, **library_backup.restore_backup_file(file.file)}
    except library_backup.BackupTooLarge:
        raise HTTPException(413, "Backup upload exceeds the 50 MB limit.") from None
    except library_backup.BackupInconsistent as exc:
        raise HTTPException(409, str(exc)) from None
    except library_backup.BackupError as exc:
        raise HTTPException(400, str(exc)) from None
    finally:
        file.file.close()


@app.get("/api/library/{item_id}")
def get_library_item(item_id: str, source_fingerprint: str | None = None):
    if not JOB_ID_RE.fullmatch(item_id): raise HTTPException(404,"Transcript not found.")
    record=library.get(item_id)
    if not record: raise HTTPException(404,"Transcript not found.")
    _check_source_fingerprint(record, source_fingerprint)
    return {**record, "source_fingerprint": _source_fingerprint(record["source"])}


@app.put("/api/library/{item_id}")
async def edit_library_item(item_id: str, request: Request):
    _check_browser_origin(request)
    if not JOB_ID_RE.fullmatch(item_id): raise HTTPException(404,"Transcript not found.")
    return await run_in_threadpool(_decode_and_apply_library_edit, item_id, await request.body())


def _decode_and_apply_library_edit(item_id: str, raw: bytes):
    # Use the same strict JSON admission as saved records. Decode and validate
    # large transcript edits in the worker, not on the ASGI event loop.
    try:
        data = library._decode_optional_json(raw)
    except (ValueError, RecursionError):
        raise HTTPException(400, "Invalid JSON.") from None
    return _apply_library_edit(item_id, data)


def _apply_library_edit(item_id: str, data: Any):
    record=library.get(item_id)
    if not record: raise HTTPException(404,"Transcript not found.")
    if not isinstance(data,dict): raise HTTPException(400,"Invalid edit body.")
    fingerprint = data.get("source_fingerprint")
    _check_source_fingerprint(record, fingerprint)
    expected=data.get("expected_updated_at", record["updated_at"])
    if (isinstance(expected,bool) or not isinstance(expected,(int,float)) or
            expected != record["updated_at"]):
        raise HTTPException(409,"The saved transcript changed. Reload it before saving again.")
    title=data.get("title")
    changes=data.get("segments")
    if not isinstance(title,str) or (title != record["title"] and (not title.strip() or len(title)>180)):
        raise HTTPException(400,"Title must be 1–180 characters.")
    old=record["segments"]
    if not isinstance(changes,list) or len(changes)!=len(old):
        raise HTTPException(400,"Every segment must be preserved in the original order.")
    updated=[]
    try:
        title.encode("utf-8")
        for original,change in zip(old,changes):
            if not isinstance(change,dict): raise HTTPException(400,"Invalid segment.")
            text=change.get("text"); speaker=change.get("speaker",original.get("speaker",""))
            if (not isinstance(text,str) or not isinstance(speaker,str) or
                    (text != original["text"] and (not text.strip() or len(text)>5000)) or
                    (speaker != original.get("speaker", "") and len(speaker)>80)):
                raise HTTPException(400,"Invalid segment text or speaker label.")
            text.encode("utf-8"); speaker.encode("utf-8")
            # Preserve unchanged fields byte-for-byte, including paragraph breaks
            # and legacy empty speaker labels. Normalize only actual user edits.
            item = dict(original)
            if text != original["text"]:
                item["text"] = text.strip()
            if speaker != original.get("speaker", ""):
                if speaker.strip():
                    item["speaker"] = speaker.strip()
                else:
                    item.pop("speaker", None)
            updated.append(item)
    except UnicodeEncodeError:
        raise HTTPException(400,"Edit contains invalid Unicode text.") from None
    try:
        revision=library.update_revision(item_id,title if title == record["title"] else title.strip(),updated,expected_updated_at=expected,
                                         **_fingerprint_options(fingerprint))
    except library.EditConflict as exc:
        raise HTTPException(409,str(exc)) from None
    if revision is None:
        raise HTTPException(404,"Transcript not found.")
    # Job polling and its result card must describe the same saved version as
    # library downloads after an edit, including invalidated AI exports.
    with lock:
        if item_id in jobs and jobs[item_id].status == "done":
            saved = library.get(item_id)
            if saved is not None:
                _refresh_completed_job(item_id, saved, "Edits saved")
    source_changed = updated != old
    message = ("Edits saved. Previous translations, summaries and source highlights were cleared because the transcript changed."
               if source_changed else "Edits saved. Existing translations, summaries and source highlights were preserved.")
    return {"ok":True,"id":item_id,"updated_at":revision,"source_changed":source_changed,"message":message}

def _fingerprint_options(fingerprint: str | None) -> dict[str, str]:
    return {"expected_source_fingerprint": fingerprint} if fingerprint is not None else {}


def _generation_source(item_id: str, kind: str, expected: float, source_fingerprint: str | None = None):
    try:
        source = library.generation_source(item_id, kind, expected_updated_at=expected, **_fingerprint_options(source_fingerprint))
    except library.EditConflict as exc:
        raise HTTPException(409, str(exc)) from None
    if source is None:
        raise HTTPException(404, "Transcript not found.")
    return source


def _generate_saved_enhancement(item_id: str, kind: str, expected: float, source_fingerprint: str | None = None):
    # Re-read after the request reaches the single inference worker, so a
    # queued request whose source was edited never spends model time.
    segments, language = _generation_source(item_id, kind, expected, *(() if source_fingerprint is None else (source_fingerprint,)))
    try:
        if kind == "summary":
            _release_audio_models()
            value = summarize_segments(segments, source_language=language)
            if not value:
                raise library_backup.BackupError("No summary was returned.")
            library_backup._validate_timed_enhancements(segments, {}, value)
            _validate_generated_json(value)
        else:
            if language == kind:
                value = [dict(segment) for segment in segments]
            else:
                _release_audio_models()
                value = translate_segments(segments, kind, source_language=language)
            library_backup._validate_timed_enhancements(segments, {kind: value}, None)
            for segment in value:
                _validate_generated_json(segment)
        revision = library.add_generated_enhancement(item_id, kind, value, expected_updated_at=expected, **_fingerprint_options(source_fingerprint))
    except library.EditConflict as exc:
        raise HTTPException(409, str(exc)) from None
    except (EnhancementError, library_backup.BackupError) as exc:
        raise HTTPException(422, str(exc)) from None
    except library.UnreadableTranscript:
        raise
    except Exception as exc:
        print(f"[LinkScribe] Saved enhancement failed ({type(exc).__name__}) for {item_id}")
        raise HTTPException(500, "Local generation failed; the saved transcript was retained.") from None
    if revision is None:
        raise HTTPException(404, "Transcript not found.")
    with lock:
        saved = library.get(item_id)
        if saved is None:
            raise HTTPException(404, "Transcript not found.")
        _check_source_fingerprint(saved, source_fingerprint)
        if saved["updated_at"] != revision:
            raise HTTPException(409, "Output was saved, but the transcript changed again. Reload it.")
        _refresh_completed_job(item_id, saved, "Saved local enhancement")
    return saved


@app.post("/api/library/{item_id}/generate/{kind}")
async def generate_library_enhancement(item_id: str, kind: str, expected_updated_at: float, request: Request, source_fingerprint: str | None = None):
    _check_browser_origin(request)
    if not JOB_ID_RE.fullmatch(item_id):
        raise HTTPException(404, "Transcript not found.")
    if kind not in {"en", "el", "summary"}:
        raise HTTPException(400, "Unsupported saved enhancement.")
    args = (item_id, kind, expected_updated_at) + (() if source_fingerprint is None else (source_fingerprint,))
    await run_in_threadpool(_generation_source, *args)
    slot = _saved_generation_slot
    if not slot.acquire(blocking=False):
        raise HTTPException(429, "A saved transcript is already queued for local generation. Try again when it finishes.")
    dispatch_lock = threading.Lock()
    started = False
    rejected = False

    def dispatch():
        nonlocal started
        with dispatch_lock:
            if rejected:
                return
            started = True
        try:
            return _generate_saved_enhancement(*args)
        finally:
            # Once started, the worker owns the slot even if submit raised.
            slot.release()

    try:
        future = pool.submit(dispatch)
    except Exception:
        with dispatch_lock:
            if started:
                raise HTTPException(503, "Local generation dispatch could not be confirmed. Reload the saved transcript before retrying.") from None
            # An executor can enqueue a callback before failing to start a
            # thread. Fence it before relinquishing the generation slot.
            rejected = True
        slot.release()
        raise HTTPException(503, "The local worker is unavailable. Try again.") from None
    # A cancelled queued future never enters dispatch and owns its slot until
    # cancellation. A running future releases it in dispatch's finally block.
    def release_cancelled(done):
        if done.cancelled():
            slot.release()

    future.add_done_callback(release_cancelled)
    return await asyncio.wrap_future(future)


@app.post("/api/library/{item_id}/highlights")
def create_library_highlights(item_id: str, request: Request, expected_updated_at: float | None = None, source_fingerprint: str | None = None):
    _check_browser_origin(request)
    if not JOB_ID_RE.fullmatch(item_id):
        raise HTTPException(404, "Transcript not found.")
    record = library.get(item_id)
    if record is None:
        raise HTTPException(404, "Transcript not found.")
    _check_source_fingerprint(record, source_fingerprint)
    if expected_updated_at is not None and (
            not math.isfinite(expected_updated_at) or record["updated_at"] != expected_updated_at):
        raise HTTPException(409, "The saved transcript changed. Reload it before selecting highlights.")
    try:
        highlights = select_highlights(record["segments"], source_language=record["language"])
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None
    # Older local clients may omit the revision, but selection must still be
    # bound to the exact snapshot read above and return its committed receipt.
    try:
        revision = library.set_highlights_revision(item_id, highlights, expected_updated_at=record["updated_at"], **_fingerprint_options(source_fingerprint))
        if revision is None:
            raise HTTPException(404, "Transcript not found.")
    except ValueError:
        raise HTTPException(409, "The transcript changed during selection. Reload it and try again.") from None
    # Re-read under the same lock used by editor/delete cache refreshes.
    with lock:
        saved = library.get(item_id)
        if saved is None:
            raise HTTPException(404, "Transcript not found.")
        _check_source_fingerprint(saved, source_fingerprint)
        if saved.get("highlights") is None or saved["updated_at"] != revision:
            raise HTTPException(409, "The transcript changed during selection. Reload it and try again.")
        _refresh_completed_job(item_id, saved, "Source highlights saved")
    return saved


@app.delete("/api/library/{item_id}")
def delete_library_item(item_id: str, request: Request, source_fingerprint: str | None = None,
                        expected_updated_at: str | None = None):
    _check_browser_origin(request)
    if not JOB_ID_RE.fullmatch(item_id):
        raise HTTPException(404,"Transcript not found.")
    with lock:
        try:
            options = {}
            if source_fingerprint is not None:
                options["expected_source_fingerprint"] = source_fingerprint
            if expected_updated_at is not None:
                options["expected_updated_at"] = expected_updated_at
            deleted = batch_store.delete_library_record(item_id, **options)
        except batch_store.DeletionConflict as exc:
            raise HTTPException(409, str(exc)) from exc
        if not deleted:
            raise HTTPException(404,"Transcript not found.")
        if item_id in jobs:
            _set(item_id, status="error", stage="Transcript removed from library",
                 error=batch_store.REMOVED_ERROR, preview="", segment_count=0,
                 language="", method="", library_id="", extras={}, warnings=[], unsaved_cleanup_warnings=[],
                 finished_at=time.time())
        # The UUID directory contains temporary app exports, even if the
        # process restarted and no longer has the corresponding Job object.
        try:
            shutil.rmtree(DATA_DIR / item_id)
        except FileNotFoundError:
            pass
        except OSError:
            return {"ok": True, "cleanup_warning": (
                "The library record was deleted, but temporary files could not be removed. "
                f"Check the local data/{item_id} directory.")}
    return {"ok":True}


@app.get("/api/library/{item_id}/download/{file_type}")
def library_download(item_id: str, file_type: str, source_fingerprint: str | None = None):
    if not JOB_ID_RE.fullmatch(item_id) or file_type not in FORMATS:
        raise HTTPException(404,"File not found.")
    record=library.get(item_id)
    if not record: raise HTTPException(404,"Transcript not found.")
    _check_source_fingerprint(record, source_fingerprint)
    name=_export_key(file_type,record)
    if not name: raise HTTPException(404,"Requested enhancement not available.")
    return _transcript_download(record, name)

