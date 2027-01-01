# Live job source binding — 2027-01-01

Parent: 3e0299cda89a28ab0421cab9434f7f7c17f5706f; draft PR #2 feature head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Read V1-RELEASE-GATES and preceding bundle-build and recovered-runtime evidence.

## Reproduced defect and correction
A completed in-memory job could advertise or export a different recording after its library row was removed/replaced by another local database process or a library-only backup restore. A foreign library pointer could also serve the wrong job even with the same URL. Edits and enhancement generation could refresh the old job cache from an unrelated recording.

Status now checks job ID and exact native source bytes with a read-only SQLite query, without decoding large transcript payloads or initializing the library. Missing/mismatched sources return an explicit error projection without links, preview, or enhancements; no durable or cache mutation. A busy database returns a retryable 503 with a one-second SQLite busy timeout. Downloads reject mismatches before serving the saved snapshot. Editing, enhancement and highlight refreshes only update a matching completed job. Standalone library access to the restored recording is retained. This establishes source binding, not generation identity for a replacement with an identical source.

## Verification
Recovered source archive SHA256 0d26b2b12bf9f63b8dfcd1b31896458c3d1a7721dad730813aaa78feae9982a0, base 149986a900eb08ef6ac1b7480ac434b1ad2a2a45 (59 commits behind parent). Reconstructed complete app.py, library.py, batch_store.py and library_backup.py from the actual parent diff, verifying Git blob identities: 6491829eaa96c5ffe4e72a9b73c412c142725fd3, b633eb746fd44f5b1890c96e8eefee4a40447af0, 2e7fb1f3cbd2fd0727b2aaf26df6b533ef188240, 4517b2baa82ddae7471ef3620678e58ad0ed4d53, respectively. Other modules are archive versions; not a full exact-head checkout.

Initial focused regression: 8 failures in 2.60 s, including actual wrong-source HTTP 200. Candidate focused: 12 passed in 5.45 s. Combined command:

python -m pytest -q -rs tests/test_job_source_binding.py tests/test_process_restart_workflow.py tests/test_deleted_job_cache.py tests/test_app.py tests/test_single_archive_stream.py tests/test_bilingual_saved_exports.py tests/test_highlights_integration.py tests/test_media_cleanup_failure.py tests/test_subtitle_warning_edit.py tests/test_export_selection.py tests/test_batch_recovery_regressions.py tests/test_saved_output_evidence.py --tb=short

77 passed, 6 optional Chromium skips, 26.34 s pytest / 28.33 s wall, peak test-process RSS 164700 KiB, exit 0. Final test-only portability edit removes question mark from the filename and uses an 11-character fixture video ID; focused tests rerun: 12 passed in 5.53 s. Final published blobs match local tested bytes:
- app.py 65e0e1624766a0235e9fac355c1e8a09191a2de3
- library.py 68b5e839c154a014600e7a5c2b7d6490bd562068
- tests/test_job_source_binding.py e8c026938e20a285a5311bdf0c6ef6b2c1952bf8

Actual Uvicorn processes, HTTP, SQLite, owned multipart WAV, mixed link batch, export, backup/restore and restart exercised with controlled provider and model fixtures. New regression removes a row via a separate SQLite connection, restores a different Greek recording via HTTP, verifies old-job status/download refusal and retained library download, then restarts and verifies durable batch mismatch. Also checks native UTF-8/UTF-16 encodings and embedded NUL, wrong pointers, missing rows, source BLOB corruption, and a real exclusive SQLite lock.

## Limits and next work
Exact PR workflow 51499765927 failed all platform jobs; actual log fetch for job 159211952554 returned HTTP 404 BlobNotFound. Direct git ls-remote failed DNS resolution; pip download faster-whisper==1.2.1 returned no matching distribution despite public PyPI listing. av, ctranslate2, onnxruntime, yt-dlp unavailable locally. No redundant hosted rerun requested. No fresh native speech/model inference, live provider, full browser, full dependency install or cumulative exact-tree qualification. Resource measurement is test-process scope only. Version remains 0.3.0; no release gates changed or closed. Next priority full current-tree recovery and native dependency/inference qualification, then draft PR integration.
