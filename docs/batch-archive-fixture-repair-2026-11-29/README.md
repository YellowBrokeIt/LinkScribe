# Batch ZIP durable fixture repair — 2026-11-29

Parent: 5147df8e0825a989d731d59d2447c71e7ff64252. Draft PR #2. Read V1-RELEASE-GATES.md and batch-archive-snapshot-2026-11-29/README.md.

Actual hosted run 46283397227 failed on Ubuntu, macOS and Windows with the same two tests: test_mixed_batch_keeps_available_exports_and_explains_missing_subtitles and test_batch_creates_only_outer_zip_preserves_warnings. Ubuntu: 1015 passed, 2 failed, 54 subtests passed; Windows/macOS: 1009 passed, 2 failed, 6 skipped, 54 subtests passed each. The tests mocked batch_store.get; production now uses archive_snapshot, so neither fixture had a durable batch journal. Both failed with Batch not found in persistent history. The new concurrent archive regressions did not fail.

Replace only the outdated mock setups with real batch_store.create, mark_item and mark_batch calls against the existing isolated database. Preserve every original export assertion, including warning fidelity, missing unrepresentable subtitles, available files, exact component bytes and one outer ZIP only. Assert the durable completion result. No application code changed.

Local reproduction: 2 failed (0.12 s), then 2 passed (0.06 s), using real SQLite WAL and ZIP generation with copied production archive, export and batch journal functions, a lightweight library schema/fixture and preconstructed highlights (not actual highlight selection). Full application/hosted checks remain required. Exact locally tested test-function Git blob hashes, matched via GitHub before commit:
- timing bounds: d8fa69bd29aa04c78300f6ab509b7a436e92a922
- export selection: 2e02b9bb06cb4f054780c842c17b6c461075171d

Prior failure: https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46283397227

No version or gate changes. No new model inference, provider success or resource fit claimed.
