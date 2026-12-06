# Media cleanup failure isolation — 6 December 2026

Exact development parent: 222ab8d3ee983848e2a229fd24e7a4baafb57f53, draft PR #2. Source recovered from candidate artifact 15958747615, outer SHA-256 011764b3a48c6de968e8cc2f86dd511820c04ca12f10118d9851526f3d1756f2; inner archive SHA-256 6b9e0f3dbab1da85088eacfbfc1124a2dcdeafafffd1c21269cd30ade55954bc matches manifest. Direct Git clone remains blocked by local DNS. The previous isolated Greek schedule correction is not incorporated or discarded; it has no push-triggered workflow on that review ref.

## Reproduction and correction

A local HTTP/API regression injects PermissionError at the actual unlink boundary. On the exact parent the upload test raised from finally; both batch cases stopped after the first item, even if a transcript was already saved. Three of three new controls failed. This is a deterministic injected storage fault, not a reported real provider incident.

The first proposed solution moved cleanup ahead of publication; the broader run exposed 17 failures (333 passed), including a real subprocess crash/restart test and saved-record recovery controls. That approach was abandoned rather than changing the expectations. The final candidate retains save-before-cleanup, attempts all media and partial-file unlinks, reports safe actionable warnings on failure, and prevents a cleanup failure from aborting later batch items. Successful-record warnings are appended transactionally to the current SQLite record without overwriting user edits, translations or existing provenance; failed-item warnings are carried in the existing journal error. Live polling remains working through cleanup, and a standalone queue slot is not released prematurely. Deletion remains authoritative; strict startup cleanup prior to reprocessing remains unchanged.

## Verification

Python 3.13 local selected regression command:
```
python -m pytest -q tests/test_media_cleanup_failure.py tests/test_media_upload_spool.py tests/test_batch*.py tests/test_single*.py tests/test_process_recovery.py tests/test_provider_failure_messages.py tests/test_library*.py tests/test_backup*.py tests/test_export_selection.py tests/test_warning*.py tests/test_features.py tests/test_release_readiness.py --tb=short
```
Final result: 352 passed in 13.20 s, including five new focused controls, actual HTTP multipart transport, SQLite journal and exports, cleared in-memory state, a threaded polling/cleanup boundary, and existing subprocess crash/restart. The intermediate corrected version passed 350 before adding the two final controls. The new tests use controlled processing responses, not new ASR or provider inference. Exact locally tested Git blob IDs:
- app.py: 324773077867176fcf8ef6078ef3606aff87c253
- library.py: 0119a64678419c8c8207b064987f39cb6d79c136
- tests/test_media_cleanup_failure.py: 025bfece46840ab5236ef2f20c00d2a51eb1e647

The parent exact push platform, browser, candidate-archive and offline-bundle runs succeeded; independent QA 47582168917 and live source 47582168924 failed. Their results are not new-head verification. No extra expensive hosted run was dispatched. Native OS permission failure, full browser verification of this candidate, fresh model inference, restricted provider acquisition, and whole-machine resource approval remain open.

If the OS refuses deletion, media can remain; the warning is not a guarantee of erasure. If the warning transaction itself fails or raw provenance is damaged, the live warning remains and the persistence failure is logged without overwriting the record; durable warning recovery then is not guaranteed. The transient on-disk diagnostic snapshot predates post-save warning metadata; authoritative API downloads regenerate from the current library. Startup recovery retains its existing fail-closed handling of an uncleared interrupted input. No version, default model, provider policy or release criterion changed. No v1.0 gate is closed.

