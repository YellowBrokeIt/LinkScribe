# Non-destructive title edits with damaged provenance — 2026-12-02

Parent `6d6556839a0b646be3198278751d0391b6255b7e`, draft PR #2. Exact-head release gates and latest processing-metadata-read evidence reviewed before work. Git ls-remote still failed DNS resolution; connector source used.

## Reproduction and fix

An invalid UTF-8 SQLite TEXT metadata field caused the UPDATE path to fail when selecting metadata even for a title-only edit. Other malformed JSON, non-object, prohibited and nonfinite metadata caused uncaught errors on source edits. Title-only edits now read only source segments and revision, preserving every raw enhancement/provenance field and updating the batch title atomically. Source changes read raw metadata separately as bytes within the same transaction, validate the original object and edited object, and raise the existing EditConflict (mapped to HTTP 409 by the inspected app handler) rather than silently persisting the recovered read view. All original data remains intact on conflict; healthy source edits still invalidate stale derived work. No backup or model validation changed.

## Verification

Local Python exact-function replay, real SQLite:
- Parent: 6 failed, 3 passed (0.20 s), including the reproduced SQLite UTF-8 decode error.
- Candidate: 9 passed (0.13 s).
- Six malformed metadata classes, raw fields and batch journal preservation during title-only edit, no mutation on source edit rejection or stale revision, healthy source edit behavior in UTF-8, UTF-16le and UTF-16be databases.
- Parent and candidate FNV-1a fingerprints over stripped function bodies: _connect 120059ac, _transaction fe8727fc, _plain 15487366, _processing_metadata_json 5262bb9e, _next_revision cf58e9a4; update_revision parent 7557bd61, candidate 4593209a.
- Exact tested regression file Git blob c3ace8c007b3b923ba9d479fc0456f1e46bdf521.

Full app/HTTP/browser and hosted verification not run; the existing HTTP conflict mapping was read, not executed. No new model execution, provider QA, packaged installation or release approval. No acceptance gate weakened. No redundant hosted workflow manually dispatched.
