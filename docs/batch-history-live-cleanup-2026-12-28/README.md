# Live cleanup diagnostics in batch history — 2026-12-28

Parent: 468c7b1b5e1abd246ba42613722d79ac6fa872b5. Draft feature: c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Version remains 0.3.0; no gate changed.

## Reproduced defect and correction

A real directory unlink failure followed by a SQLite trigger rejecting the warning update left the completed batch detail showing one warning-bearing item while recent batch history reported zero. The history endpoint now counts the live-only cleanup diagnostic only for the matching completed journal item, batch identity and existing saved library ID. The persisted warning path remains unchanged. No old subtitle warnings are resurrected, and exports/backups do not claim a failed write was durable. Volatile diagnostics can still disappear on process restart or job expiry.

## Executed verification

Recovered archive artifact 17728649153 for 4fd493d84dce8eeb241f908f851e5e0c1633604e. Nested archive SHA-256 ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc matched its manifest. Reconstructed and verified exact parent production blobs via line comparison:

- app.py: a582c7b4385b97817232400795f96cd9c0ad56a4
- library.py: bcfedd926cab246298d6ae49d60abbbb55810073
- batch_store.py: 5b771cf7a863d49ad21880afc4a8d99df51b480b
- library_backup.py: ea8d58217f00c6980e06e68b5c4b1fbc251a23a4
- source_highlights.py: 1abff52cbde71e464d3d408fb76296b96a5d0b40
- sources.py: c1199acfefd7ab5af8b28e64acde16800f4af1b7

Other modules and browser asset are retained historical archive versions, not a fully current tree. The existing process restart test was reconstructed separately and matched its current blob 22e6640d8dfc766f3be5a76ccd2cc40bd5157117.

Parent exact application with final new regression: 1 passed, 2 failed in 1.02s. Actual log reported IsADirectoryError then IntegrityError. Both failures were the zero warning count for a matching completed item. Candidate 3/3 including successful persistence, edit, Greek search, JSON/batch ZIP, backup, volatile-state loss, wrong batch/library identity and deletion controls. Candidate app blob 494b7ee4b189e36a2c6f4af478f2276deb6c9af1; test blob b9e666783e14043e5df4401fc5a4c1ac5fa63581.

Executed combined command:

    python -m pytest -q tests/test_batch_history_live_cleanup.py tests/test_process_restart_workflow.py tests/test_cleanup_warning_storage_failure.py tests/test_media_cleanup_failure.py tests/test_saved_before_ack_cleanup.py tests/test_terminal_batch_recovery_cleanup.py tests/test_cleanup_media_case.py tests/test_job_cleanup_links.py tests/test_batch_warning_damage.py tests/test_batch_warning_storage.py tests/test_library_batch_edit_identity.py tests/test_library_edit_conflicts.py tests/test_library_title_only_edit.py tests/test_highlight_refresh_race.py tests/test_highlights_integration.py tests/test_saved_highlight_revision.py tests/test_restored_library_edits.py tests/test_subtitle_literal_text.py tests/test_submission_receipts.py --tb=short

180 passed, 3 skipped in 16.75s. The two exact current process tests also passed separately (10.21s), launching five independent Uvicorn processes with real HTTP multipart, worker pool, SQLite, Greek search, English/Greek projections, chapters, highlights, speaker labels, upload/link/mixed batch completion and denied-item retention, legacy subtitle repair, per-record/batch ZIP integrity across restart, and duplicate-safe backup restoration into a separate database. ASR, provider acquisition, speaker and translation/summary outputs are controlled fixtures; not actual media/model quality evidence. New regression's volatile-state loss is a memory clear, not a restart; the separate existing process tests execute real restarts.

## Remaining

Direct Git DNS unavailable. Renewed Ubuntu hosted job 159155279324 log request returned HTTP 404 BlobNotFound. Current local Chromium launched (144.0.7559.96), but loopback browser navigation returned ERR_BLOCKED_BY_ADMINISTRATOR; actual HTTP through httpx passed. Native yt_dlp/faster_whisper/PyAV/CTranslate2 not installed locally. No new hosted job dispatched. Complete current-source integration, live permitted-provider and speech/model quality, real browser and packaged installation/resource qualification remain open. No acceptance gate weakened or closed. The separate cumulative review branch preserves the active draft feature and all previous checkpoints.
