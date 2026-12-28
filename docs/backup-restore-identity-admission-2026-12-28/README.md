# Restore identity admission and rollback — 2026-12-28

Parent 3901db55fac98d6c2fced1699322cfe1fbd0f182; draft feature c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Version remains 0.3.0; release gates unchanged.

## Reproduced defects

The preceding restore implementation counted direct inserts but treated all skipped INSERTs as duplicates. A real SQLite BEFORE INSERT trigger with RAISE(IGNORE) on the second new ID returned success with one purported duplicate absent from the destination. An AFTER INSERT trigger deleting that second new ID also returned success. A pre-existing ID was submitted to the INSERT engine before its conflict was ignored, so a BEFORE INSERT trigger could abort otherwise non-destructive duplicate restoration.

Check each ID inside a single BEGIN IMMEDIATE transaction, skip existing rows before invoking insert triggers, require exactly one direct insert and check immediate presence of the inserted ID. Silent rejection raises the existing BackupInconsistent conflict and rolls back earlier rows and ordinary transactional trigger writes. All staged rows are still consumed and verified before commit. No format, checksum, record cap, timestamp, or duplicate-preservation policy changed. Arbitrary destination triggers that change other rows or change content are not comprehensively detected; the application does not install these fault-injection triggers.

## Executed verification

Recovered nested archive from artifact 17728649153; manifest SHA-256 ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc matched. Reconstructed exact current library_backup.py blob ea8d58217f00c6980e06e68b5c4b1fbc251a23a4 and confirmed exact current tests/test_restore_staging.py blob 0a14754a0bb8086730f24bffdbbe3425605a1f6d. Surrounding library.py (4abfb830b020d2de3c81bfb78f7480138370e9a1) and source_highlights.py (247d4a4ce54588c2e6712d6775d1c6a7ff01d256) are historical archive versions, not the current tree.

Exact parent with final new regression: 2 passed, 3 failed in 0.57s; candidate 5/5 in 0.28s. Real disk-backed SQLite, independent source/destination files, bilingual segments, speaker label, translation, summary, ZIP backup, transactional trigger writes, preserved local edit, two concurrent restores and repeat restores. The first combined run exposed a pre-existing stale exception assertion in the exact current staging test (260 passed, 1 failed). The preceding conflict implementation already wraps SQLite IntegrityError in BackupInconsistent; update the test to check the actual public conflict AND the original IntegrityError cause/message, and retain rollback and resource-close assertions. Final combined command:

    python -m pytest -q tests/test_backup_ambiguous_input.py tests/test_backup_chapter_order.py tests/test_backup_deflate_completion.py tests/test_backup_temporal_alignment.py tests/test_backup_text_damage.py tests/test_backup_validation.py tests/test_backup_zip_member_bounds.py tests/test_restore_staging.py tests/test_streamed_backup.py tests/test_backup_restore_admission.py --tb=short

262 passed in 6.90s. Most surrounding tests are retained historical archive versions. Exact tested candidate blobs: library_backup.py d93769ccb527f7e785aa8bf1d2b203b1134c366d; tests/test_restore_staging.py e0ec2d680da213ff5c67562a541e1c92d87f9610; tests/test_backup_restore_admission.py c2f902f5f8fa850de979c8d20a6e92883dba1359.

Separate single-run local sanity benchmark: same generated 5,000-record bilingual fixture (33,309-byte ZIP), fresh database, then duplicate reimport, actual counts verified. Parent 0.297s initial / 0.270s repeat, peak process RSS 109,912 KiB. Candidate 0.271s / 0.189s, 109,716 KiB. This small, highly compressible fixture and one trial per implementation do not establish maximum-size restore performance or whole-machine resource qualification.

## Remaining

Renewed hosted job log 159155279324 returned HTTP404 BlobNotFound. The feature-head push workflows report failures; their cause remains unverified here. Direct Git DNS unavailable; local PyAV, faster-whisper and yt-dlp unavailable. No new hosted run dispatched. No new full HTTP/browser, actual ASR, provider or installation evidence, and no release gate closed. The separate cumulative review branch preserves the active draft feature and previous checkpoints.
