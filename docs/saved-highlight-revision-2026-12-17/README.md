# Saved source highlights: revision-safe browser editing — 2026-12-17

## Baseline and integration

Read the feature ref, draft PR #2, release gates, and latest PR continuation record. All five push workflows of exact parent 25764dd8d5da52dfd426adb31cdd01f8354fe728 were complete (platform/browser/archive pass; independent language and live-provider failures). Verified the reopened-generation review commit 1e70a9c2986196df4f687734e9024524eb96aa1c was exactly one fast-forward commit and verified both previously tested production/test blobs against GitHub. Fast-forwarded the feature branch with expected head 25764dd; raw ref readback matched. Stable branch unchanged.

Reconstructed local source from actual candidate artifact 17076991053, inner SHA-256 39bdd7109b05f8ff7670e920ec717fc1156684b8e721c3e4940e34d9a865be17. Applied the intervening HTML and test changes from the verified review commit; reconstructed Git blob identities exactly matched 93fb299cbd1707f8808ddba2e0cc89897020411d and 1837c75cfb3b9e5174a0f4303b816a4a6bf85a0b. All four modified existing files matched their parent Git blobs before edits.

## Reproduced defects and correction

A saved source-highlight request could ignore an externally changed revision, including a title-only edit. The browser also left its own revision stale if a user typed during highlight selection, or closed/reopened the record while the request was pending. The next Save failed even though no other source edit had occurred. Four focused controls failed against parent production code: stale admission, atomic write admission, dirty editor save conflict, reopened editor missing completion.

Browser requests now include the exact saved revision. The API checks it before selection, inside the SQLite write transaction, and verifies the exact committed revision before returning the record. Old local callers omitting the optional parameter retain their original contract. The browser reconciles only the requested revision, keeps newer unsaved text, and serializes its own Save until the highlight request finishes. A response for another or newer saved revision cannot be adopted. Source changes still invalidate saved highlights; title-only external edits retain them.

## Verification

- Initial four focused controls failed on the parent, including actual Chromium Save failure: The saved transcript changed. Reload it before saving again.
- Candidate: PYTHONPATH=. LINKSCRIBE_BROWSER_EXECUTABLE=/usr/bin/chromium pytest -q tests/test_saved_highlight_revision.py --disable-warnings: 6 passed (10.28s).
- After restoring the exact intervening test file: PYTHONPATH=. LINKSCRIBE_BROWSER_EXECUTABLE=/usr/bin/chromium pytest -q tests/test_saved_local_generation.py tests/test_saved_highlight_revision.py --disable-warnings: 18 passed, 1 optional retained-native-artifact replay skipped (25.83s).
- Selected broader API/storage regressions: 314 passed, 10 optional skips (5.97s); this run used the archive's original saved-generation test file before the two intervening browser controls were restored and run above. Command: PYTHONPATH=. pytest -q tests/test_highlight_refresh_race.py tests/test_highlights_integration.py tests/test_library_edit_conflicts.py tests/test_library_revision_admission.py tests/test_library_revision_clock.py tests/test_library_title_only_edit.py tests/test_library_translation_search.py tests/test_bilingual_saved_exports.py tests/test_saved_summary_browser.py tests/test_saved_local_generation.py tests/test_library_core_mutation_damage.py tests/test_library_connection_lifetime.py tests/test_mandatory_source_mutations.py tests/test_streamed_backup.py --disable-warnings.
- Added the new test file to the existing hosted browser workflow, without changing its prior checks.
- Exact tested Git blobs: app.py 64d8333a204b090fe011663783019df18ffe0dec; library.py 8a1281b4f605ca80a63beb69886f747eb24d8f79; static/index.html b203a4244e404b507111b5f07aa239e99e9d12eb; .github/workflows/browser-qa.yml bbe7f2b93f2173bf6a2eb75e78a2b6e51926a29b; tests/test_saved_highlight_revision.py 4a86aae6007b709d5523763c2a1afc8f9480eba6.

## Exact-parent hosted evidence

Inspected actual jobs/logs and downloaded artifacts rather than repeating failed workflows. Independent QA run 49966326403 passed both API suites, fresh Linux install, actual upload and structural summary checks. Actual translation job 154014399643 failed: eight automatic passes, two review flags and two errors; artifact 17075788884 confirms source-language prose unchanged in the objects/times case and changed completed action into decision in the long community-archive case. Neither is semantic approval.

Live-source run 49966326488, artifacts 17076194833 and 17076253660: Dailymotion actual link recognition passed both alone and in a mixed batch with one real YouTube failure. Distinct-process restart retained both record IDs and identical batch export. Silence and white noise passed. Three YouTube acquisitions required sign-in; one Vimeo required sign-in; one public Vimeo player returned HTTP401. Overall provider gate failed. No login restrictions bypassed, no identical failed native experiment re-requested.

## Limitations

Actual Chromium/FastAPI/SQLite with an isolated ASGI bridge, not full network HTTP. No fresh native inference in this patch. Pending saved AI generation is still not restart durable. Browser waits for in-flight highlight selection before allowing another Save; unsaved corrections remain editable. Review checkpoint is isolated while integrated workflows run, no release gate weakened or closed. Version remains 0.3.0.
