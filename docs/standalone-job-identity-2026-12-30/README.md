# Standalone cleanup job identity — 2026-12-30

Parent `86690bab77d45c47638e47c58ebad37dd91bf234`; active draft PR #2 feature head `c7d4f84478a0a70a7ed22924048cf0a30544b9f7`. Reviewed latest continuation comment 8213586334 and docs/V1-RELEASE-GATES.md (acceptance table and evidence rules).

## Defect and correction

A real SQLite TEXT/BLOB identity comparison allowed an otherwise valid receipt to authorize startup media deletion even when a second receipt or a batch member stored the same job identifier as BLOB. Reproduced with UTF-8, UTF-16le and UTF-16be databases, including actual ASGI startup removing the ambiguous media. Treat byte-equivalent IDs in the declared database encoding and UTF-8 as conflicting evidence; never authorize cleanup from a BLOB receipt. Native TEXT and saved transcript are still required; an unrelated malformed identity does not prevent ordinary cleanup. No migration, journal repair, resubmission, provider-policy change or changed release threshold.

## Verified execution

Downloaded historical Actions artifact 17728649153; manifest inner ZIP SHA-256 ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc verified. Reconstructed the entire current parent batch_store.py from GitHub source differences; Git blob 3922ba318db2b47bf604af22a9f2ddd450faa52a matched. Candidate blob 4ac52b9881ec0a9fd42e6d3eac9b8dffc01ae022; regression test blob a7e36f541e5cd0f27263ea9d31cd82118b94f25a.

45 new local tests: parent 27 passed, 18 failed (12 admission and six actual startup media removal failures); candidate 45 passed. Fifteen ASGI tests enter the real lifespan twice, check media removal/preservation, retained export bytes, unchanged SQLite receipts and Greek transcript TXT downloads. Batch fixtures are terminal to isolate standalone cleanup. Combined selected regression suite 115 passed in 4.00 seconds (Python 3.13, Linux).

    python -m pytest -q tests/test_standalone_receipt_job_identity.py tests/test_batch_receipt_atomicity.py tests/test_submission_receipts.py tests/test_receipt_preflight.py tests/test_job_cleanup_links.py tests/test_cleanup_media_case.py tests/test_media_cleanup_failure.py tests/test_cleanup_warning_storage_failure.py tests/test_saved_before_ack_cleanup.py tests/test_terminal_batch_recovery_cleanup.py

The current startup cleanup helper and lifespan invocation were inserted into the historical application for these local tests. The remaining app, library and older regression fixtures are historical, not a fully recovered exact cumulative runtime. No native ASR, live provider, generated translation or browser qualification.

## Remaining qualification

Fresh direct Git access failed DNS. Feature independent QA run 51499765900 (Python 3.13 job 159155250758) log retrieval returned HTTP404 BlobNotFound; the feature candidate archive run 51499765877 has no artifacts. Native PyAV, faster-whisper, CTranslate2 and yt-dlp are unavailable. No redundant hosted execution. Version remains 0.3.0; no gate weakened or closed. Continue full runtime reconstruction and actual native workflows from this checkpoint or verified newer work.
