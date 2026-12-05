# Saved processing provenance read recovery — 2026-12-02

Parent `8813a924cbbcb149893ff0d88f965d5cce3e9ceb`, draft PR #2. The exact-head release gates and latest batch-highlight parity evidence were read before choosing this work. Direct git ls-remote failed DNS resolution; source was retrieved through GitHub.

## Failure and repair

Real SQLite data with invalid UTF-8 TEXT, malformed JSON, a non-object, malformed warnings, nested invalid Unicode, nonfinite values or prohibited provenance could crash or produce unsafe JSON in ordinary library reads and the shared batch archive reader. The shared projection now reads optional processing metadata as bytes, and the read view validates it using the existing bounded metadata validator. Readable warnings and valid provenance survive malformed warning entries; if the remaining provenance is invalid, the read view exposes only independently valid warnings and an explicit recovery notice. All raw data, revisions and journal records remain unchanged. Core data failures continue to propagate. The strict backup reader still uses its own raw SELECT and validation; editing and writes are unchanged.

## Verification

Python 3.13.5, exact relevant function bodies in a local harness and real SQLite:
- Parent: 11 failed, 5 passed (0.22 s). Actual SQLite invalid TEXT decoding error reproduced.
- Candidate: 16 passed (0.22 s).
- Individual and batch snapshot views agree, original text, translations and summaries retained, JSON safe, both notices retained for simultaneous optional highlight and metadata damage, healthy Greek provenance unchanged in UTF-8, UTF-16 BLOB and UTF-16 LE/BE databases, mandatory segment failure still propagates.
- Raw row bytes, revisions and journal unchanged in all cases.
- Test Git blob: c85e2734c335566c4c31f7c73754924900b5869c.
- UTF-8 FNV-1a fingerprints of exact function bodies: parent _connect 120059ac, _transaction fe8727fc, _row 260dadd0, _processing_metadata_json 5262bb9e, _select_record d9058006, get b80b6101; candidate _read_processing_metadata d413996a, _row 7a469ca5, _select_record 15ad4f64. Batch _db 966c06b4, _read_batch 52e96379, archive_snapshot 8e48d272. Harness did not invoke the highlight validator (absent or malformed JSON only).

Full app import, actual ZIP/HTTP, browser and hosted verification are not claimed for this checkpoint. No new model execution, resource measurement, provider access, or v1.0 approval. No release criteria weakened. No redundant hosted AI workflow manually dispatched.
