# Batch poll / edit subtitle-availability race — 2026-12-28

Parent c6e36c3121b6677deb3a89dd9acb7c601ab24749; feature/PR #2 c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Read release gates and latest continuation evidence first.

A completed batch polling request copies cached job warnings, then reads the saved library warnings independently. A real expected-revision edit can commit between these two reads. The cached projection then advertises obsolete source/translation subtitle unavailability, even though the library and available exports have changed. Ordinary sequential API editing already refreshes the cache; a race, not a sequential stale-cache assertion, is the reproduced defect. Only the three recognized revision-specific subtitle availability notices are reconciled against an existing saved record. Other live-only diagnostics, including a cleanup notice whose persistence failed, are retained. The whole response is not a single cross-table transaction: an interleaved poll may still carry the previous title; a subsequent poll observes the committed title.

## Exact production-source recovery

Downloaded actual historical Actions artifact 17728649153; manifest commit 4fd493d84dce8eeb241f908f851e5e0c1633604e and SHA-256 ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc matched the extracted inner source ZIP. Reconstructed six complete current production files by applying line deltas between connector reads at that commit and the current cumulative parent. Local Git blob hashes matched the current connector results exactly:

| File | Parent blob |
|---|---|
| app.py | 7da42ba2daf78038e0036799e7d0b25b5c43b6f8 |
| library.py | bcfedd926cab246298d6ae49d60abbbb55810073 |
| batch_store.py | 0e232ce24844b8968f7a90f3613d2ad37b66c7e4 |
| library_backup.py | ea8d58217f00c6980e06e68b5c4b1fbc251a23a4 |
| sources.py | c1199acfefd7ab5af8b28e64acde16800f4af1b7 |
| source_highlights.py | a189f1374aec42d5f0f959628e13960835aea84e |

Other dependencies and frontend remain from the historical archive, not a complete exact-head checkout. Initial selected integration run (before six-file reconstruction was complete) had 28 failures, 1364 passes, 11 skips. All 28 failed because historical synthetic batch table fixtures lacked status/error columns. Recovered already-published current versions of test_library_connection_lifetime.py, test_library_core_mutation_damage.py and test_metadata_edit_damage.py; exact blob hashes respectively 68a59fae53c2e568096e6cc228d5f9b143142fa3, dfaace53f99eabf6cf43ad72f245fc88d0ae5092, 075d7f005cfee3da2cb105538976f2224750cd1c. No gate/fixture expectations weakened. The selected suite then passed 1392, skipped 11 before sources/highlights recovery.

## Actual verification

Linux x86_64, Python 3.13.5. New regression uses actual FastAPI TestClient/ASGI endpoints, SQLite, real concurrent requests with Events, actual processing/exports/highlight selection and backup/restore. Captions, translated text, cleanup fault and worker scheduling are controlled boundaries, not live provider or model results. Earlier exploratory sequential assertions failed because the cache was correctly refreshed by the edit; replaced that invalid premise with the explicit interleaving above. Corrected regression: 2/12 parent, 12/12 candidate. Combined with cleanup warning persistence and media cleanup: 21 passed. All twelve cases verify mixed batch completion, denied-source retry offer, title-only preservation, revision-checked source edit, library search, JSON/subtitle downloads, warning consistency, batch ZIP report, cache-cleared read and backup restore into a separate SQLite database.

Selected cumulative backend run: 1413 passed, 11 skipped in 26.10 s. Command: python -m pytest -q tests/test_batch*.py tests/test_backup*.py tests/test_library*.py tests/test_restored_library_edits.py tests/test_streamed_backup.py tests/test_terminal_batch_recovery_cleanup.py tests/test_live_batch_subtitle_refresh.py tests/test_cleanup_warning_storage_failure.py tests/test_media_cleanup_failure.py

Candidate app.py blob 6d281106cb4cd4d9685ced4ce48cb0f48b61b4c4; new test blob 99b74b60502a6a31732de6566d9ebc2ac1eaf8e7. No actual process restart or full browser run in this regression, and no fresh speech/provider/language-model accuracy, packaged installation or whole-machine resource qualification. Direct Git access failed DNS; actual feature workflow 51499775348 Ubuntu job 159155279324 returned HTTP404 BlobNotFound on this run. No redundant hosted rerun, no version or gate change. Version remains 0.3.0.
