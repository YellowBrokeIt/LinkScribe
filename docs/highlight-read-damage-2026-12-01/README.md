# Damaged optional highlights read isolation — 2026-12-01

Parent acc2ea8d13962dfa8cc737dce4f1d36163a1a421. Draft PR #2. Version unchanged. Read the release gates and batch warning isolation evidence at the exact parent. Direct checkout again failed DNS resolution, so the local regression used the exact relevant repository function bodies and real SQLite, not a whole-application checkout.

## Reproduction and correction

A record with otherwise readable source, translations, summary and processing metadata became inaccessible when optional highlights contained malformed UTF-8 SQLite TEXT (the database fetch failed before the existing recovery guard). A second actual failure occurred with deeply nested highlights JSON raising RecursionError. The ordinary record reader now selects only optional highlights as raw bytes; all other fields retain their existing decoding. The existing source-binding validator remains active, and recursion errors in the optional field enter the existing explicit warning/recreate path. The damaged raw record remains unchanged. The strict backup reader in library_backup.py is unchanged. Corruption of the core transcript is not concealed.

## Focused local verification

Python 3.13.5, real SQLite temporary databases, repository-derived _connect, _transaction, _row, get and actual highlight validation helpers (not a mocked validator).
- Parent: 2 failed, 11 passed.
- Candidate: 13 passed in 0.14 s.
- Controls: invalid SQLite TEXT, deep nesting, malformed JSON, malformed blob, numeric/shape/surrogate values, valid Greek source and excerpts with UTF-8 and UTF-16 LE/BE database storage and UTF-16 BLOB, missing highlights, missing record, and core corruption still propagates. Raw highlight bytes, storage type, source bytes, warning bytes and revision are compared before/after reads.
- Tested function-body FNV-1a fingerprints match the remote source: _connect 120059ac, _transaction fe8727fc, parent _row 2c45dbb1 / get 1478301a, candidate _row 260dadd0 / get 86596989. Unchanged validator and helpers: _normalize 3b15e6a6, _finite_time 349fc153, _source_details 94f614fc, _excerpt 9c4d3498, validate_highlights 41bdd33f.
- Exact locally tested regression Git blob: 0985a72d4445b0edba9bae1190c14e14b8a033f6.

Full app/API/browser and hosted verification are outstanding. No new model execution, resource measurement, or v1.0 gate closure. No change to strict backup acceptance, source validation, provider policy or release thresholds. No redundant costly hosted AI execution requested for this SQLite-only fix.
