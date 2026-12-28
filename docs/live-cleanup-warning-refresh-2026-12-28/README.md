# Live cleanup diagnostics across saved edits — 2026-12-28

Parent: 040c6a7888e52df65dcb032be1677e013ee2233c. Draft feature: c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Version remains 0.3.0; release gates unchanged.

## Reproduction and correction

A completed upload, link or batch item can encounter an actual temporary-media unlink failure after saving. If SQLite also rejects the processing-metadata update, the worker correctly reports the cleanup warning and the explicit non-persistence notice in memory. However, the next rename, transcript edit, highlight selection or saved enhancement calls _complete_job, replacing the whole live warning list with persisted metadata. This concealed an unresolved cleanup problem before any restart.

Track only those non-persisted cleanup diagnostics separately on the job and merge them with the current saved revision's warnings, deduplicating. Clear that private list on unreadable/removal terminal paths. Do not retain obsolete subtitle warnings, change database contents, or imply that a failed write was durable. Existing retention/expiry semantics remain unchanged; a failed write is still not guaranteed to survive process termination.

## Executed verification

Recovered archive artifact 17728649153 for 4fd493d84dce8eeb241f908f851e5e0c1633604e. Nested archive SHA-256 ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc matched its manifest. Applied cumulative comparison patches to recover and verify these exact parent blobs locally:

| File | Git blob SHA |
| --- | --- |
| app.py | 3b3304b149309e3ee2e2ef490c5d99f00aac44fb |
| batch_store.py | 5b771cf7a863d49ad21880afc4a8d99df51b480b |
| library.py | bcfedd926cab246298d6ae49d60abbbb55810073 |
| library_backup.py | ea8d58217f00c6980e06e68b5c4b1fbc251a23a4 |
| asr_coverage_review.py | 5714d6be70f1343e707a26698a920f4b0900fd3e |
| asr_timing.py | e945ead0e9a5471623d233a6506195eb90dc474b |
| diagnostics.py | 9ab28640f6089e8d1d7886da06d678cc9367c4d3 |
| diarization.py | 440450ad2f9f49b6381e7ba740309e00b5823b11 |
| runtime_check.py | 343b038bbfcce1cd5196cf967f83d6af5895af8e |
| source_highlights.py | 1abff52cbde71e464d3d408fb76296b96a5d0b40 |
| sources.py | c1199acfefd7ab5af8b28e64acde16800f4af1b7 |

All root Python modules compile and app imports as version 0.3.0. Other surrounding files are historical archive files unless independently verified. Not a complete current-tree reconstruction.

- Parent: python -m pytest -q tests/test_live_cleanup_warning_refresh.py — 12 failed, 12 passed in 3.65s. All failures were the missing live cleanup warning after the four refresh actions on three submission routes. Actual terminal output showed IsADirectoryError during unlink and IntegrityError during the rejected SQLite update.
- Candidate: python -m pytest -q tests/test_live_cleanup_warning_refresh.py tests/test_cleanup_warning_storage_failure.py tests/test_media_cleanup_failure.py tests/test_saved_before_ack_cleanup.py tests/test_terminal_batch_recovery_cleanup.py tests/test_cleanup_media_case.py tests/test_job_cleanup_links.py — 52 passed in 5.65s.
- Additional regression: python -m pytest -q tests/test_batch_warning_damage.py tests/test_batch_warning_storage.py tests/test_library_batch_edit_identity.py tests/test_library_edit_conflicts.py tests/test_library_title_only_edit.py tests/test_highlight_refresh_race.py tests/test_highlights_integration.py tests/test_saved_highlight_revision.py tests/test_restored_library_edits.py tests/test_subtitle_literal_text.py tests/test_submission_receipts.py — 147 passed, 3 skipped in 5.66s.
- Candidate app.py blob a582c7b4385b97817232400795f96cd9c0ad56a4. New regression test blob 9e8194d81043cef6fc08e0c8b52b7b3d6ebd9c4b.

The new test uses real FastAPI TestClient requests, a real single-thread executor, actual filesystem unlink failure, SQLite trigger rejection, successful-write negative controls, actual edits/highlights/same-language generation, JSON/SRT and batch ZIP downloads, and backup restoration into a separate database. ASR/acquisition replaced with controlled source segments; no provider/model quality claim. Durable batch ZIP and saved records intentionally do not claim persistence of a failed write. A broader test attempt timed out and is not counted.

## Remaining

Direct Git DNS unavailable; renewed hosted Ubuntu job 159155279324 log request returned HTTP 404 BlobNotFound on this run. Native yt_dlp/faster_whisper/PyAV/CTranslate2 not available locally. No new hosted runs. Remaining full-current source integration, real speech/acquisition, Greek and English semantic quality, actual browser and packaged installation/resource qualification. No gate changed or closed. The separate cumulative review branch preserves the draft feature and all previous checkpoints.
