# Saved edit receipt and reopened editor — 2026-12-17

The previous review checkpoint 199be79e40ff51def4f63c749930416202900d74 was integrated into feature/linkscribe-v03-reliability with expected head 910fd140acb62088f42b1a77b18fa3b2b63fb46d after all five exact-parent push workflows completed. The three platform jobs had the same obsolete color assertion already corrected in the review checkpoint (Ubuntu 5234 passed, 1 failed, 42 skipped, 68 subtests); new native language QA is pending. Actual live run 49999863576 logs show Dailymotion, silence, white noise and restored ordinary recognizer tail check passed; five YouTube/Vimeo acquisitions still failed, so live-source workflow failed overall. No access bypass or acceptance changes.

## Reproduced defect and correction

A pending PUT could commit while a user closed and reopened the same transcript on its pre-save revision. The prior client discarded the save response solely on session mismatch, leaving stale text, speaker labels, translations and revision. A delayed pre-save GET could also open stale content even after the PUT completed. The new client binds the save receipt to the exact original revision; a reopened clean editor refreshes from the receipt, and a reopened dirty editor merges only actual later title/text/speaker changes against the reopened baseline, retaining committed values for untouched fields. A known stale delayed GET is reread. A newer independent revision is not rebased. Backend optimistic concurrency checks remain unchanged.

## Local verification

Recovered source archive artifact 17091140590 at 910fd14; inner SHA-256 ef280a0407b384eb91ea2e9c09ff2b805bf835a970c5c68f5f202fcad91712b2. The parent static/index.html and tests/test_bilingual_saved_exports.py hashes match 199be79 exactly. Local API code is the archived 910fd14 version (the later review changes the highlight endpoint and color test, not the edit route). Actual Chromium via the existing isolated API bridge, actual FastAPI/SQLite and persisted exports, with controlled network ordering in the browser fixture.

- Parent: LINKSCRIBE_BROWSER_EXECUTABLE=/usr/bin/chromium PYTHONPATH=. pytest -q tests/test_saved_edit_reopen.py --disable-warnings — 3 failed, 1 passed in 29.16s. Clean reopen, dirty reopen, and delayed GET failed; independent newer revision passed.
- Candidate: same command — 4 passed in 20.39s.
- Additional targeted regression: LINKSCRIBE_BROWSER_EXECUTABLE=/usr/bin/chromium PYTHONPATH=. pytest -q tests/test_bilingual_saved_exports.py -k 'browser_comparison or dual_target_routes or single_target_legacy' --disable-warnings — 3 passed in 7.12s. A combined broader browser invocation exceeded its deadline; no full-suite pass claimed.

Tested blobs: static/index.html 0d1edb58fc8060a3d325ed7f3a99349d153845c8; tests/test_saved_edit_reopen.py bf9899ffa1da8384ba1c8a86cd6353be431ea0d1.

Direct Git DNS unavailable and native Ollama not installed. No fresh native speech/translation inference, full HTTP browser verification, or whole-machine resource qualification in this run. Keep this checkpoint on an isolated review branch while 199be79 hosted checks run; no duplicate inference dispatch. No version or release gate changed.
