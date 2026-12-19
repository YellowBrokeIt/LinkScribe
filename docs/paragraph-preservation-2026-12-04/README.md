# Paragraph-preserving text exports and edits — 2026-12-04

Parent c87c5b5884538929051923abb71088bef7176db8, maintained branch, draft PR #2. Recovered actual candidate archive 15800775464, outer SHA-256 bcb136931e666214efa36ed7946e2b55913655d7fb00b0fa2cee4efcf87e46ab, manifest and inner SHA-256 7931d0948518224eb7ae21f474d706db01e94c296c1fce31b2e17a7dde4a8562 verified. Parent app.py blob e3311b8c14b4e83807c0a21977eb850a67b9f9f9 matched connector. Direct Git DNS unavailable.

## Reproduced defects and production change

The actual FastAPI TXT download replaced saved Greek paragraph breaks with spaces. The same renderer was used for translated TXT, batch/single ZIPs and live preview. The editor also flattened internal line breaks in newly edited text before persisting, even though its browser input is a textarea. Two new end-to-end local regression cases both failed on the parent. Separate plain-text rendering from subtitle line flattening; preserve stored text verbatim in TXT and preview, with the established speaker prefix. Keep internal whitespace in changed editor text while retaining existing outer trim, input limits, optimistic revision, invalidation and untouched fields. Subtitle formatting stays single-line and existing cue timing/markup rules unchanged. No migration or rewrite of saved records; search index normalization unchanged.

## Local verification

Selected API/library/backup/batch/highlights/timing/export suite: 334 passed + 24 subtests in 16.24s. Additional app/features/independent QA/v03/release readiness suite: 97 passed in 11.07s. Compileall passed. New tests exercise real local HTTP routes and SQLite, Greek original/English translated TXT, VTT/SRT unchanged, live preview, disk outputs, both single ZIPs, batch ZIP, edits, search, backup/delete/restore. Controlled text inputs, not new speech/model inference. Tested app.py blob 045057ce6d2c59ea47c3f40eeee86cd6d0c5673d; tests/test_paragraph_exports.py ebfb546d718d51d484bee3064f7c5fedde9cc604. Full suite and browser rerun not claimed. Existing 11000-character preview cap remains, TXT retains whole text. Earlier flattened text cannot be recovered automatically.

## Exact-parent actual workflow outcomes

Platform push/PR, browser 47250714785, candidate archive installation 47250714695, independent Python 3.11/3.13, fresh Linux and actual upload passed. Independent QA 47250714712 failed. Actual translation job 144766069605 finished all 12 with 6 pass, 4 review, 2 errors; semantic unreviewed. Actual summary job 144766069647 logged 3/6 structural passes: Greek workshop 238.547s, Greek quotation 240.162s failed, long English 23.635s failed, long Greek 678.215s failed. No new model experiment repeated. These are exact-parent outcomes, not new-head results. Provider/ASR quality, speaker and whole-machine resource gates remain open.

Next: materially different bounded language strategy, actual provider and speech quality gates; no release criteria changed or closed. Version remains 0.3.0.
