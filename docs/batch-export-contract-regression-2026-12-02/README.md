# Cross-platform batch export contract regression — 2 December 2026

Parent `ae9e18435f2095b1e2c53a0b9df8d78df74ba891`, draft PR #2. Read the acceptance gates and the latest bounded-warning record before selecting work.

## Actual hosted failure

[LinkScribe tests 46786635674](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46786635674) completed on the exact parent. All three jobs failed the same two parameterized assertions in tests/test_batch_archive_snapshot.py: malformed optional processing metadata was expected to make the whole item fail, whereas the new read recovery intentionally keeps both items and their original content with a warning. The six remaining mandatory-JSON failure cases passed.

| Job | Actual log ID | Result |
| --- | --- | --- |
| Ubuntu | 143138189322 | 2 failed, 1521 passed, 54 subtests passed |
| Windows | 143138188790 | 2 failed, 1509 passed, 12 skipped, 54 subtests passed |
| macOS | 143138189282 | 2 failed, 1515 passed, 6 skipped, 54 subtests passed |

This is a stale test contract, not evidence that the full suite is green. Do not revert the non-destructive metadata recovery merely to satisfy the old assertion.

## Correction

Preserve the six original hard-failure assertions for malformed segments, translations and summaries, the concurrent snapshot and connection-release tests. Replace the two obsolete metadata assertions with eight stronger HTTP/SQLite/ZIP cases (both batch positions, four damage forms). Each requires both completed records and zero failed items, explicit notice in the manifest and transcript JSON, unchanged healthy warning, unchanged source/speaker/timestamps, and every ordinary transcript/translation/summary/chapter export present. Compare every unaffected archive member byte-for-byte against the clean pre-damage download. Require exact raw row and journal preservation. No production code, provider rules, strict backup checks or acceptance criteria changed.

## Local verification

Direct Git checkout still fails DNS. Retrieved exact parent source with the connector; used an extracted-function harness with the full batch_store module, real temporary SQLite/WAL databases, actual FastAPI TestClient and streaming response, actual archive and rendering functions. No highlights in this fixture; full application startup/dependencies, inference, browser and installation not exercised. Original exact test file Git blob d99833b8d9bcecafccbee58505bcacc1895ff0eb: **2 failed, 9 passed** (same failure as hosted). Corrected locally tested test blob dfc3bed5f11f14857cdf21c58a0fa7ec77191b38: **17 passed** (0.79s final run). Negative controls: suppress early recovery notice, 6/8 new tests fail; omit English translation exports, 8/8 new tests fail. Reverted both temporary mutations before final run.

Exact parent source binding: full batch_store blob ff3b29e84a55f105ed59f3b35869cf55f0b7e45e; all selected function bodies matched FNV-1a fingerprints between local and connector text. Key fingerprints: library _connect 120059ac, _transaction fe8727fc, _read_processing_metadata d413996a, _row 7a469ca5, _processing_metadata_json 5262bb9e, _select_record 15ad4f64; app _exports af0277dd, _write_batch_archive cd91806e, _BatchArchiveResponse 9aaf322f, batch_download d22c8204. Actual route registration recreated with the same handler. Full cross-platform rerun at new SHA remains required; no redundant hosted AI dispatch. Language/speech/provider/whole-machine resources/packaged installation remain open. No v1.0 approval.
