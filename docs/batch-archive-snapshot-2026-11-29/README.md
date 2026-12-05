# Batch archive consistent snapshot — 2026-11-29

Parent: 9900311bd80706cae398bac5d3861bb7852817c5. Draft PR #2. Read docs/V1-RELEASE-GATES.md and docs/batch-startup-rollback-2026-11-29/README.md first. Parent hosted LinkScribe tests completed successfully (run 46277718807).

A batch ZIP previously took one journal snapshot and then a separate database transaction for each saved transcript. An edit or deletion committed during generation could mix revisions in the archive. The batch journal and per-record reads now use a single WAL snapshot until ZIP generation finishes; records are loaded one at a time, and the database connection is closed even when rendering fails. A subsequent download observes committed changes. A deletion committed after the snapshot begins does not retroactively modify the in-flight download. The read transaction is held during ZIP generation, not network delivery; this can temporarily defer WAL checkpointing. Long-archive resource bounds still require measurement.

Local isolated regression: before correction 2 failed and 1 passed (0.18 s); after correction 3 passed (0.09 s), Python 3.13.5 / pytest 9.0.2. Used extracted exact production archive generator and batch journal functions, real SQLite WAL and ZIP files; the transcript schema, save/edit and export renderer were lightweight harness fixtures, so full application/HTTP/browser and hosted verification are outstanding. Controlled interleavings commit the second record's edit or deletion while exporting the first. Verify original Greek text/title/warnings in the in-flight ZIP, the updated or removed record in the next ZIP, and closed connections on an injected export failure. The checked-in test targets the full app and actual library/renderer in CI.

Git blob hashes of exact locally tested source sections and test, independently matched using GitHub:
- baseline archive: 4e567178d0195e8b4e0eced63fdeaf5eab143b0b
- corrected archive: 45eabe4b7d46b47e8689e03114c5eeb331c37002
- snapshot helper: 48c3e243f6c7db6ad1470aa977e15643274bd213
- test: 1b8b50fae62d033c33e54032d65cd01bbc5d1836

No version or release gate changes. No new ASR, translation, summary, or provider verification; semantic quality and complete resource budgets remain open.
