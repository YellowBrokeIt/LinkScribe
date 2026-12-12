# Batch write admission — 8 December 2026

Parent: d2b83b68a2a6c269de36fcc3a91ca93545a9f1ff. The parent history projection safely isolates malformed
batch/item metadata, but claim_item and mark_item could still act on damaged
rows after an earlier healthy snapshot. For example, a BLOB containing
"queued" in the parent state did not prevent a child claim, and a damaged
item state could be overwritten by a late acknowledgement. Invalid UTF-8
error text also raised an unexpected SQLite decoding error.

The new shared admission check runs under the existing BEGIN IMMEDIATE
transaction before claim or acknowledgement. It checks recognized native
item and parent states and strict database-encoding source/title/error
text, including UTF-8 representability. It retains existing terminal
handling and explicit library deletion semantics. It does not repair
corrupt data, cancel an already-running media download, validate changes
between two individually valid snapshots, or claim that all journal
columns have been hardened.

## Local verification

Python 3.13.5, native SQLite, pytest; exact extracted _db, create,
claim_item and mark_item production function bodies plus the new helper.
The harness supplies a minimal library connection and transcript table,
not the full application. Local source function length/FNV-1a readback
checks match the parent and candidate. The same test file is published
unchanged.

- Parent: 6 passed, 31 failed (0.92 seconds).
- Candidate: 37 passed (1.06 seconds).
- UTF-8, UTF-16LE and UTF-16BE; valid-looking BLOBs, malformed UTF-8,
  byte-level saved journal preservation, unrelated healthy item handling,
  missing IDs and terminal/removal behavior.
- These tests simulate damage after an earlier read; they are not a
  multithreaded worker integration test.

Parent exact-head platform run 48116529842 failed before test execution:
all three jobs have null steps, Ubuntu job 147655337871 log retrieval
returned HTTP 404 BlobNotFound. Direct Git access failed DNS resolution.
Local yt_dlp, faster_whisper and av are unavailable. No manual hosted retry
was dispatched. Full application, browser, model-quality and package gates
remain open. Version 0.3.0 and all release thresholds unchanged.
