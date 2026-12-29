# Batch source storage admission — 2026-12-29

Parent cumulative checkpoint: ffb7a8d2b6166493e7231b763eccf86490623787. Draft PR #2 feature head: c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Latest continuation and release gates reviewed.

## Reproduced defect and correction

A batch journal item with a same-ID saved transcript could appear successful even when its source column was a SQLite BLOB, including bytes exactly equal to the canonical URL. Source comparison had been performed only when both columns were native TEXT. The read projection now detects non-TEXT saved source storage independently and projects a local error, not a usable library link. Valid matching text and the existing distinct-source error are preserved. No rows are rewritten by reads.

## Verification

Recovered historical source ZIP from Actions artifact 17728649153; verified archive and manifest. Reconstructed exact cumulative batch_store.py (parent blob 16f6356ce5103c609a36f9a9e95d996726f0c75e). New regression matrix uses real SQLite UTF-8/UTF-16LE/UTF-16BE, matching and mismatching BLOBs, healthy and differing text, and done/working/queued item states. Tests exercise durable reads, HTTP detail/history, ZIP content and unchanged database rows.

- Parent: 18 passed, 18 failed.
- Candidate: 36 passed.
- Broader selected batch/library/backup regression: 745 passed, 9 skipped after restoring three current test fixtures (initial historical-fixture run: 723 passed, 26 failed, 9 skipped).
- Additional failed-batch archive suite: 4 passed.
- Exact tested production blob: 7e361532ea78482f074fb4cbdc93b984976aaece.
- Exact tested regression blob: 24f70741b5f58aa78d9e7769a5b1d4c5b649f210.

Surrounding app/library modules are historical; this is not full exact-head integration. Native dependencies unavailable. Latest cumulative hosted run 51791080374, job 160112353523, failed with no steps/artifacts and logs return HTTP 404 BlobNotFound. Older offline bundle artifact 15956945479 also returned 404. No duplicate hosted run, native speech, browser or packaged qualification claimed. Version and release gates unchanged.
