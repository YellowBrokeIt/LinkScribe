# Bounded saved batch warnings — 2026-12-02

Parent `5571f84b265a1701324a169dda730677e7811df8`, draft PR #2. Reviewed the exact-head release gates and latest metadata-edit evidence. Direct Git checkout still fails DNS; connector source used.

## Reproduced defect and correction

Batch history could emit warnings exceeding the existing 4,096-character, 100-entry or 32 KiB processing-provenance contract, and did not report invalid nested provenance. Reproduced with real SQLite. The warning-only read now rejects oversized arrays, filters individually invalid strings, validates the cleaned metadata using the existing write validator, and retains separately valid warnings with an explicit diagnostic on damaged metadata. If the warning list itself exceeds the aggregate bound it returns the diagnostic rather than emitting the oversized list. Existing blank/nonstring/duplicate filtering and empty legacy metadata behavior remain intact. No database changes, model requests, backup acceptance or write-validator changes. This bounds emitted warnings, not the initial raw SQLite/JSON read or whole-machine resource use.

## Local verification

- New exact-function regression tests at parent: 7 failed, 3 passed (0.19s).
- Candidate: 23 passed (0.20s), including all 13 unchanged earlier batch-warning tests and 10 new tests.
- ASCII and Greek warning length, UTF-8 byte budget, count, prohibited nested fields, nonfinite values, depth, exact valid length boundary, UTF-8/UTF-16le/UTF-16be, raw data unchanged, prior malformed Unicode and 502-record chunk tests.
- Exact source FNV-1a fingerprints over stripped function bodies: _connect 120059ac, _transaction fe8727fc, _processing_metadata_json 5262bb9e, get_processing_warnings parent 4d2a593c, candidate 47d9ae7a.
- Locally tested regression blob 18451f9c1ae4636596dbf7c53eb7d5db1e83e448; existing regression blob 3ccbcbaef2b4702d46c432cee6704d1f125f0bbb.

Full repository, HTTP/browser and hosted verification remain outstanding. No new language model execution or release-gate closure. No redundant hosted inference requested. Prior semantic/provider/speech/resource/package blockers remain.
