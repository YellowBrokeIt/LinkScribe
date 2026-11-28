# Monotonic library revisions — 2026-11-29

Parent a742bcf1237c81e10b8329595510766ff417f5f4; draft PR #2; version 0.3.0. Read V1-RELEASE-GATES.md and the latest summary-speaker-context record. Parent PR platform run 46196393451 completed successfully.

## Defect and repair

The edit conflict guard used wall-clock seconds as a revision. A backwards clock adjustment could reproduce a prior revision, accepting a stale browser snapshot after intervening edits. Saving highlights could also reuse the current revision on an identical clock tick or go backwards. Both mutation paths now advance the saved revision under their existing SQLite write transaction: use the current clock if newer, otherwise the next representable float above the previous revision. Reject a non-finite successor instead of storing an unusable revision. Existing API and storage format, editing, source validation, and gate criteria are unchanged. This protects consecutive updates to an existing record, not all possible deletion/reimport identity changes.

## Local verification

Recovered actual source artifact 15278988794 (2ee8bdd); the production library.py SHA ba5b38771c9eef908cce57446b81f42935a35f47 and source_highlights.py SHA 9afdffb09f231dbb7f0d1ef4c8ae9ed36fa1ed79 exactly match parent. Existing edit and highlights integration tests also match parent. Four newly added tests failed on unmodified library code (rollback, same-tick and backward-clock highlight saves, nonfinite successor). Following the repair:

    python -m pytest -q tests/test_library_revision_clock.py tests/test_library_edit_conflicts.py tests/test_library_paging.py tests/test_library_unicode_search.py tests/test_highlights_integration.py tests/test_backup_validation.py tests/test_batch_live_deletion.py

80 passed in 2.22 seconds. Real SQLite persistence, highlight selection and existing controlled HTTP and backup regressions. Surrounding app files came from the earlier artifact, not the entire exact current tree; full current hosted verification remains necessary. No new ASR/model/provider inference or semantic/resource gate approval. Previously reported model quality and access blockers remain open.

Tested Git blob SHAs: library.py 37233b6b363af52f26ac97204e23a617dc0c2e54; tests/test_library_revision_clock.py 73bcedda11c60aa5b04cfc956582d12903829b27.
