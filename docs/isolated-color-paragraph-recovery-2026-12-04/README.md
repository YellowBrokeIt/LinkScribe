# Isolated color-conflict paragraph recovery — 2026-12-04

Parent b1e9e6910176cac23db9d6acd979803415a1b4a4, draft PR #2. Exact parent candidate archive workflow 47305164914 artifact 15825677764, outer SHA-256 a895968a770300f97c53af033d2dabd93cb0639d5f66bb8f6637e3c11e37000a, inner SHA-256 2f41fa4127e7acfd352f7939f1ef25a7411ce674907f449bd3e3e0b6a0398128; manifest names exact parent. Direct Git access failed DNS resolution.

## Actual evaluation and failure

Independent QA 47305165001: API Python 3.11/3.13, fresh Linux installation and real upload/Whisper/SQLite/exports passed; both language jobs failed. Separate platform, browser and candidate archive workflows 47305165009, 47305164891, 47305164914 passed. Translation artifact 15827656266 ZIP SHA-256 a6a5dc07118226af346623f89c9ef5a24d7301a9561807b2f10869144f180599, report SHA-256 07a24d3231cab2f67a2bc7d8ad1cbca44cc9fc08be3cf1370dba910281bbf02b. All 12 translations completed: 7 automatic passes, 4 reviews, 1 error. The short objects-and-times case actually recovered the two explicit colors, retaining other entries; this is a narrow correction, not approval of its full meaning or fluency. The long English archive still changed yellow box to red; the raw two-paragraph retry returned only two sentences from the first source paragraph, dropping LA-27, 16:30 and the entire second paragraph. The number guard rejected it.

Summary artifact 15827595340 ZIP SHA-256 62b137405bec7bfbf00c3f5c606856f800d45a4f6d28102af55041bf50344865, report SHA-256 2054acd2947befd4494a47ef37d92430e25e403ae72752f5bc2d0935a4fa4508. Four short structural passes; long English failed after 17.203s (regular truncated note guard), long Greek after 401.721s (compact truncated note guard). No semantic approval.

## Candidate

Only when an existing color-only recovery has matching paragraph counts, exactly one conflicting paragraph and every other paragraph passes existing final validation individually, retry only the affected original paragraph using the one-entry JSON protocol already used for ordinary isolated color retries. Reassemble with the exact source separators; keep existing whole-segment and per-paragraph checks and the shared one-retry cap. Otherwise retain the existing full-paragraph retry. No output substitutions, extra calls, model changes, deadlines or acceptance changes. Paragraph count and structural validation cannot prove semantic alignment; the retained first Greek archive paragraph has actual meaning/fluency errors, so this is not a solution to overall bilingual quality. The new isolated request may still fail or lose useful discourse context.

## Verification

Focused updated/new tests: parent 32 passed/3 failed; candidate 35 passed. Selected translation/summary/robustness suite 834 passed in 5.25s. Actual archive source and both recorded replies retained in test. Synthetic minimally corrected color reply verifies preservation and bounded reassembly; counterfactual truncated reply remains rejected. Numeric damage in neighboring paragraph takes the original full retry. No new inference.

Actual short and long cases replayed through the real transport builder with recorded Qwen3:4b four-thread requests, responses and cleanup. Parent 11/11 exact. Candidate 10/11 exact (short case unchanged, actual corrected output reproduced; long case only existing last retry changed). Non-message/schema transport fields, deadline and model unchanged. Long retry user payload shrinks from 762 to 474 UTF-8 bytes and output cardinality from 2 to 1. Old actual truncated response still rejected, now at cardinality guard. Full native/hosted suite not run locally; exact candidate verification remains required. No manual duplicate hosted dispatch.

Tested source blobs:
- enhancements.py: 2664a12092bd6ecd5c81e857674c587d76071900
- tests/test_translation_color_objects.py: a39dc65da70f364241b96cb947a9e3e85e6364b9
- tests/test_color_retry_lexicon.py: aee98ad0a37559b9c9ced66f10f85d1971ccccb7

Version remains 0.3.0. No release gate closed or weakened. Continue materially different bilingual model/summary architecture, actual provider/acoustic workflows and whole-machine resource verification.
