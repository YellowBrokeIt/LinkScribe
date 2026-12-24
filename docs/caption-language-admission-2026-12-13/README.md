# Caption language admission — 13 December 2026

Exact parent a372a1cfb55d2376481490673607e4b9078222c7 (provider-title correction independently verified and integrated in PR #2). Source reconstructed from exact e54dc35 candidate artifact 16658565160, manifest and inner/outer checksums verified, then app and title tests matched the integrated parent Git blobs. Stable untouched.

## Reproduction and correction

A constructed caption listing returned a 33-character language code. Actual local ASGI batch/SQLite code marked both items done, persisted the invalid language code, and the real validated backup then raised BackupError for invalid metadata. A dedicated parent reproduction of that failure passed. Six malformed-language controls and the batch regression failed on parent (7 failed, 4 passed); no actual provider supplied these values in this run.

Validate listed language codes using the existing persisted text contract (UTF-8, max 32 characters) plus nonblank before sorting/fetching. Reject the malformed listing rather than guessing a language or silently switching tracks. Valid language codes including regional and non-English/Greek tags are preserved exactly. Existing Smart/captions mode behavior and provider restrictions unchanged. Captions-only mode cannot invoke audio fallback. No model or quality gate changes.

## Local verification

PYTHONPATH=. pytest -q tests/test_caption_language_admission.py tests/test_caption_admission.py tests/test_provider_title_admission.py tests/test_provider_metadata_reuse.py tests/test_link_metadata_admission.py tests/test_batch*.py tests/test_backup*.py tests/test_library*.py tests/test_export_selection.py tests/test_atomic_job_exports.py tests/test_failed_batch_archive.py tests/test_restored_library_edits.py tests/test_streamed_backup.py --tb=short -k 'not native_yt_dlp'

1343 passed, 2 skipped, 1 deselected in 26.91s. All 11 new controls passed. Actual local ASGI batch, SQLite, ZIP report and validated backup/restore passed with simulated caption listing/fetch. Bad item remains an explicit failure, second Greek caption item persists and restores exactly. No live caption provider, fresh process restart, full suite, native inference or full resource/semantic approval. Native yt_dlp dependency unavailable. Local tested app blob 2f538b5c756a3f0ba7aa4c2969335c5d653ed184, new regression blob 1ff13859b5092873ad6ba0ef79cd73537bcf1a5f. Version stays 0.3.0.
