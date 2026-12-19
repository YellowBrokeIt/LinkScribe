# Protected-name recovery diagnostic regression — 1 December 2026

Parent: 05a619f4fd305a152de56f78665ea28168a67efe. Draft PR #2. Version stays 0.3.0.

## Exact-parent failure and root cause

[Push matrix](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46645518418) and [PR matrix](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46645528828) failed on Ubuntu, Windows and macOS. [Actual Ubuntu log](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46645518418/job/142635589485) shows 1 failure, 1386 passed, 54 subtests: `tests/test_features.py::test_collapsed_greek_names_warn_and_preserve_original_library_and_exports`. The [independent QA](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46645519173) API suites also failed; real upload and language-model jobs were skipped. Fresh Linux installation, candidate archive installation and browser QA succeeded, not a model-quality result.

The new protected-name retry returned the more specific marker error but concealed the initial name-collapse diagnostic from durable API warnings. No translation was saved, but the prior useful identity warning was lost. This is a production diagnostic regression, not an obsolete test assertion.

## Fix

The protected-name recovery now preserves the original distinct-name failure alongside the actual bounded recovery error, including malformed responses or invalid markers. Other recovery exceptions are re-raised unchanged. Existing marker checks, final translation guards, source preservation, request count, model settings and resource limits are unchanged. No additional inference, fabricated translation or silent fallback. The API test retains its original requirement and additionally checks both diagnostics in the saved metadata and after clearing the in-memory jobs. Unit controls test repeated collapse, empty/incomplete responses and seven invalid marker/name cases, preserving source and two-request limit.

## Local verification

Exact-parent candidate source artifact 15487951464, downloaded outer SHA-256 `2f84d0aeb290f4a910d41880ab4aaca35321f9898b393161eca1c0712e36c796`; inner source ZIP SHA-256 `1ef8bae8058f6920bc89107e8ea56b389d292d2ac89acc3ac4a750a3407c2653` matches the embedded exact-parent manifest. Parent enhancements and protected-name test Git hashes matched the repository.

- Before: exact failing API case plus existing name-recovery tests: 1 failed, 12 passed.
- After: same API case and expanded name-recovery suite: 16 passed.
- All feature/API and translation/Marian tests selected: 437 passed.
- Python compilation passed for all three changed Python files.
- Full local collection blocked by missing yt_dlp; a broader diagnostic excluding that collection file reported 1272 passed, 54 subtests and 74 failures, including missing audio/provider packages and an import-isolation assertion in this environment. It is not a full-suite pass. Hosted full tests remain required.

Tested Git blobs:
- enhancements.py: 72b2135b36fbf9f6ea84af7a7647c3daaaf353be
- tests/test_translation_protected_names.py: e9970ecb7bd31fc76a4b0729fb7c02a2ea1dc4b7
- tests/test_features.py: 42c21eb6362488f360f01ac69187850fed417374

No fresh model quality result exists for the parent because the independent workflow skipped the model jobs. The last completed real-model evidence at fb300687 remains unapproved for semantic quality. Exact-candidate hosted runs, real language inference, broader speech/speaker quality, provider access and whole-machine/long-recording resource fit remain open. No acceptance gate weakened.
