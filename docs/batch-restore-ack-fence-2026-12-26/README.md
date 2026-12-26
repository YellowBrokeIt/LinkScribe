# Batch restore acknowledgement fence — 26 December 2026

Exact cumulative parent 78b02d1f9a9a7221d01b16694d0c9c9a3121f3d7; 51 ahead / zero behind draft PR #2 head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Read V1-RELEASE-GATES.md and latest continuation comment 8084496108. Recovered archive artifact 17728649153 (outer SHA256 25a690b37fc0d68bcd4a869645a1e4ed585d7e182344666dec5aa866ed8247a4; inner SHA256 ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc), source at 4fd493d. Reconstructed exact cumulative app.py (116f5a9c8eedc8b2b44c58eebf7517596b5f1aca) and batch_store.py (380a513c6985baa305d0b880156f0755561127bf) from the compare patch; five prior regression file hashes match the cumulative parent.

## Failure and correction

A user can delete a saved transcript after the worker captures its done acknowledgement arguments, then restore the same record from a browser backup before the acknowledgement acquires the SQLite transaction. Browser backup restores transcripts only, not batch journals. The parent incorrectly marks the old batch job done, relinks the restored record and reports zero failures instead of one. A stale queued/working acknowledgement can also reopen the removed item. This is a constructed deterministic race with actual SQL and HTTP application routes, not a reported production incident.

After the existing journal and acknowledgement validation, the candidate preserves a terminal removal receipt by returning error without changing the journal or library, regardless of the incoming status. The independently restored record remains accessible and downloadable in the library; it is not silently reattached to the historical batch. Existing ordinary acknowledgements and unrelated records are preserved. No schema, policy, or release criteria change.

## Verification

Parent: 1 passed / 4 failed in 0.78 s (actual API status done, 2 completed, 0 failed rather than 1). Candidate combined: 184 passed, 2 skipped in 5.60 s, including all 5 new controls. Actual SQLite and ZIP backup, multipart restore, deletion, batch status, batch export, library TXT download, and cache-cleared status/export tested. ASGI TestClient with simulated provider/transcription work and deterministic acknowledgement interleaving; cache clearing is not a real server process restart. Supporting library.py (4abfb830b020d2de3c81bfb78f7480138370e9a1) and library_backup.py (e3bec7cfb20b5fcc6e5439501119f9fa130e1619) are archival, not exact cumulative revisions. The two skipped controls are inherited; no full cumulative app qualification claimed.

Reproduce: python -m pytest -q tests/test_batch_restore_ack_fence.py tests/test_batch_ack_identity.py tests/test_batch_ack_text.py tests/test_batch_live_deletion.py tests/test_batch_write_admission.py tests/test_batch_worker_snapshot_admission.py

Candidate blob 755249e0844a1db2eeba67c8983f772237dffff6, new test blob c5cddcb2a5e44587f61757bc42e2a406cb9b074b.

Fresh qualification job 160112353523 log retry at 05:21 UTC returned HTTP404 BlobNotFound. Git DNS failed and Faster Whisper/PyAV/CTranslate2/yt-dlp remain unavailable locally. No redundant hosted retry, no native inference, provider availability approval, or full cumulative qualification. Version 0.3.0 remains unchanged; no gate weakened or closed.
