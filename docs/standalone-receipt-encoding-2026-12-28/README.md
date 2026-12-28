# Standalone cleanup receipt identity and SQLite encodings — 2026-12-28

Parent: 92ab5437bbe06b8d5746816591f10044ca317a3c; active feature/PR #2 at c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Reviewed docs/V1-RELEASE-GATES.md and latest continuation comment 8140446498. This checkpoint extends cumulative review history, leaving active feature and stable master unchanged.

## Reproduced defects

The previous cleanup admission predicate compared the SQLite BLOB byte length with 32 and used GLOB on TEXT. It rejected valid 32-character keys in UTF-16le/be databases, accepted a 32-byte UTF-8 key with an embedded NUL and hidden invalid suffix, and allowed a valid standalone receipt to authorize cleanup despite another standalone receipt (including damaged/null keys) for the same job. These were observed against real SQLite files, including actual ASGI startup media removal/preservation failures.

The new predicate reads at most two matching receipt rows (all kinds), requires exactly one, preserves the existing transcript and no-batch-membership checks, strictly decodes the raw key and kind using the declared SQLite database encoding, requires native TEXT and exactly 32 lowercase hexadecimal characters, and admits only upload/link kinds. No schema migration, receipt mutation, resubmission, provider call, or acceptance-gate change. Ambiguous work is deliberately retained rather than deleted.

## Verification and provenance

Recovered the December 24 source archive from Actions artifact 17728649153; inner ZIP SHA-256 ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc matched the manifest. Applied GitHub compare deltas to reconstruct the exact parent batch_store.py, blob 7e6acdea6f78ac0720a29165d649c61449b23277. Inserted the exact current standalone startup helper and lifespan call into the historical app.py; other app and library code remains historical. This is a hybrid local test environment, not full exact-current application qualification.

New tests cover actual UTF-8, UTF-16le and UTF-16be databases; valid upload/link receipts, NULs, malformed TEXT insertion, uppercase/length/Unicode/BLOB/NULL keys, conflicting receipts including batch receipts, missing transcripts and batch membership. Real ASGI lifespan tests exercise actual file deletion, preserved exports and untouched library records, plus Greek transcript TXT downloads. Native ASR and language generation are not exercised.

Parent 42 passed / 12 failed; candidate 54/54 passed (3.69s). An initial malformed-byte test incorrectly assumed the SQLite CAST retained UTF-16 input bytes; corrected the fixture to verify actual UTF-8 bytes or replacement text after transcoding. Combined focused suite 124 passed (9.03s), Python 3.13.5, Linux.

    python -m pytest -q tests/test_standalone_receipt_encoding.py tests/test_batch_receipt_atomicity.py tests/test_submission_receipts.py tests/test_receipt_preflight.py tests/test_job_cleanup_links.py tests/test_cleanup_media_case.py tests/test_media_cleanup_failure.py tests/test_cleanup_warning_storage_failure.py tests/test_saved_before_ack_cleanup.py tests/test_terminal_batch_recovery_cleanup.py

Tested blob IDs: batch_store.py 5b771cf7a863d49ad21880afc4a8d99df51b480b; tests/test_standalone_receipt_encoding.py 419c294c7c1ff0b253633954800c04cbff16a0d7.

## Remaining qualification

Git DNS still fails. Native faster-whisper, PyAV and yt-dlp unavailable locally. Fresh retrieval of feature job 159211954706 returned 404 BlobNotFound; latest cumulative workflow 51791080374 has a failed job with no runner, no steps and no artifact. No redundant hosted execution. Need complete exact cumulative runtime/frontend recovery, actual provider/native/bilingual quality, full browser and packaged resource qualification. Version 0.3.0 remains; no gate weakened or closed.
