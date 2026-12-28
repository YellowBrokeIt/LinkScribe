# Standalone saved-media crash recovery and real HTTP receipts — 2026-12-28

Parent: 6d7a491236164b7675e34819c4c9203ff1364994; active feature/PR #2 at c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Latest continuation comment 8139094797 and docs/V1-RELEASE-GATES.md reviewed. This checkpoint extends the cumulative review history; it does not move the active PR or release branch.

## Reproduced defect and correction

A hard process kill after the transcript transaction committed but before the standalone worker's finally/cleanup left input.wav (upload) or audio.wav (audio link) in its UUID work directory on restart. The receipt and saved transcript survived and the export was readable; this was a real local filesystem/privacy failure, not a model-quality issue. Batch recovery already handles its own interrupted media.

Startup now finishes only post-save cleanup for a verified standalone receipt, matching committed readable source, valid receipt key, and no batch membership/conflicting batch receipt. It skips currently live jobs and never retries a submission. The existing nonrecursive media cleanup and persisted warning path are reused; retained exports and other files are not removed. Link/reparse-point directories are not followed. Unsaved, damaged, unreceipted and unknown work is left alone. This is intentionally limited to the documented single-server data-directory contract. It does not implement resumption of unsaved individual uploads or claim secure erasure. Older cleanup warnings are preserved as history.

## Real verification

Downloaded retained Actions artifact 17728649153, historical commit 4fd493d84dce8eeb241f908f851e5e0c1633604e. Its inner source ZIP SHA-256 matched the manifest: ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc. Reconstructed six parent modules using GitHub compare deltas; exact local Git blob hashes:

- app.py: 6d281106cb4cd4d9685ced4ce48cb0f48b61b4c4
- batch_store.py: 0e232ce24844b8968f7a90f3613d2ad37b66c7e4
- library.py: bcfedd926cab246298d6ae49d60abbbb55810073
- library_backup.py: ea8d58217f00c6980e06e68b5c4b1fbc251a23a4
- sources.py: c1199acfefd7ab5af8b28e64acde16800f4af1b7
- source_highlights.py: a189f1374aec42d5f0f959628e13960835aea84e

New test file tests/test_http_receipt_restart.py. Real Uvicorn processes, loopback HTTP multipart and API, worker executor, SQLite commits, hard process kills and distinct restart PIDs, revision-checked edit with stale rejection, Greek search, source highlight/summary/translation storage, ZIP integrity and identical member contents after restart and restore into a separate database. A duplicate-key resubmission returns 409 and provider/recognition call logs prove no duplicate work. Restoring a transcript-only backup imports no submission receipts. Provider access, ASR and generated-language results are controlled fixtures; no real native inference, meaning or provider acquisition claim. Other runtime dependencies and the frontend remain historical, not exact-current full qualification.

Exact parent with new suite: 1 passed, 4 failed (two actual process crashes retained media; two new admission controls lacked the new cleanup helper). Candidate: all five passed. Combined suite: 63 passed in 14.46 seconds on Linux, Python 3.13.5. The existing separate hard-kill batch recovery test also passed. Command:

    python -m pytest -q tests/test_http_receipt_restart.py tests/test_process_recovery.py tests/test_submission_receipts.py tests/test_receipt_preflight.py tests/test_batch_receipt_atomicity.py tests/test_saved_before_ack_cleanup.py tests/test_terminal_batch_recovery_cleanup.py tests/test_media_cleanup_failure.py tests/test_cleanup_warning_storage_failure.py

Candidate blobs locally verified: app.py 3b3304b149309e3ee2e2ef490c5d99f00aac44fb; batch_store.py 7e6acdea6f78ac0720a29165d649c61449b23277; regression e226dd0495bc83c8982ce9ace0c021c0622ea12d. Native PyAV/faster-whisper/yt-dlp dependencies and direct Git DNS unavailable locally. Fresh hosted feature job 159211954706 (workflow 51499765927) log retrieval returned HTTP 404 BlobNotFound on this run. No redundant hosted execution, gate weakening or closure, version bump, merge or release. Next: exact cumulative runtime/frontend recovery, full browser/native/semantic and packaged resource qualification.
