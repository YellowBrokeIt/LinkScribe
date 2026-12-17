# Saved generation: reopened editor revision reconciliation — 2026-12-17

Exact parent: 25764dd8d5da52dfd426adb31cdd01f8354fe728. This parent was fast-forwarded into feature/linkscribe-v03-reliability with expected head a2c3fbdf041c73bc5c80e9e198f002f3c6092a8f after all parent push workflows completed. The integrated source archive (candidate run 49966326454, artifact 17076991053) identifies the exact parent and its inner SHA-256 39bdd7109b05f8ff7670e920ec717fc1156684b8e721c3e4940e34d9a865be17 matched the downloaded bytes. Prior saved generation implementation verified locally again: 10 passed, one optional native-artifact replay skipped.

## Defect and repair

A real Chromium regression using the actual FastAPI/SQLite application reproduced a stale-editor failure: start Greek generation, close and reopen the same saved record before it commits, type a correction, let generation complete, then click Save. The old editor-session guard ignored the completion; Save failed with a revision conflict even though no competing source edit had occurred. The correction remained in the browser, but could not be saved without manual recovery. Now the completion reconciles only if the currently displayed record still has the exact source revision sent to generation. Preserve later unsaved edits even across reopen; do not adopt an old response over a newer saved revision. Server-side optimistic concurrency rules unchanged.

## Verification

- New focused browser control failed on exact parent (Save failed: The saved transcript changed. Reload it before saving again.). Candidate fixed it.
- Added another Chromium control for an external saved source edit after generation commits but before the response is delivered: reopening that newer revision and typing another correction must not resurrect stale translation or overwrite source.
- PYTHONPATH=. LINKSCRIBE_BROWSER_EXECUTABLE=/usr/bin/chromium pytest -q tests/test_saved_local_generation.py --disable-warnings: 12 passed, 1 optional retained native artifact replay skipped (17.77 seconds).
- PYTHONPATH=. pytest -q tests/test_highlight_refresh_race.py tests/test_highlights_integration.py tests/test_library_edit_conflicts.py tests/test_library_revision_admission.py tests/test_library_revision_clock.py tests/test_library_title_only_edit.py tests/test_library_translation_search.py tests/test_bilingual_saved_exports.py tests/test_saved_summary_browser.py --disable-warnings: 126 passed, 7 optional browser tests skipped (3.87 seconds).
- Exact tested Git blob identities: static/index.html 93fb299cbd1707f8808ddba2e0cc89897020411d; tests/test_saved_local_generation.py 1837c75cfb3b9e5174a0f4303b816a4a6bf85a0b.

## Limitations

Isolated review candidate while parent integration workflows are active; no redundant native dispatch requested. Browser tests use an ASGI bridge with actual Chromium and database, not full network HTTP. No fresh native inference; pending generation is not restart durable. Reopened editor with an already newer saved revision is deliberately not automatically rebased. Parent independent translation log job 153959128906 confirms eight automatic passes, two reviews, two errors, process exit 1; semantic quality unreviewed. Broader language, speech, speaker, provider and resource gates remain unresolved. No release criteria weakened or closed; version unchanged.
