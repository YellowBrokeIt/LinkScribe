# Stable transcript and batch archive metadata — 2026-12-21

Parent: `a741da5acc668ae871c1ce62791ac03dac99334a` (verified draft PR #2 head). Read the current release gates and continuation comment 7918802852 before selecting work.

## Actual failure

[Browser run 50855211603, job 156962260462](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/50855211603/job/156962260462) failed its initial Python/browser stage with 99 passed, 3 skipped, 1 failed. `tests/test_bilingual_saved_exports.py::test_visible_completed_downloads_survive_job_expiry` compared archive bytes before and after job expiry. Actual log reports byte 10 changed from 0xc9 to 0xca; repeated differences are in local/central ZIP header DOS time fields. Subsequent browser steps were skipped. The archive contents are not shown to be corrupt; the wall clock makes identical saved exports byte-variable. Candidate archive installation workflow passed at the parent; independent language QA was queued and platform tests in progress at initial inspection.

## Production correction

All generated transcript and batch ZIP members now use the same explicit ZipInfo metadata: DOS epoch sentinel 1980-01-01 00:00:00, stable creator system and existing 0600 permissions, existing DEFLATE compression. The timestamp is a reproducibility sentinel, not a claimed recording or edit date. No data bytes, member names/order, manifest content, stream ownership, backup manifest, provider rules or quality criteria are changed. Reproducibility is for unchanged content and same compression runtime; no cross-zlib-version byte guarantee.

## Local verification

Executed the exact fetched parent production archive writers and modified candidate in Python 3.13.5. Source extraction verified against fetched UTF-16 FNV-1a fingerprints: parent transcript writer cc388b17, batch writer d475a2be, combined e3a9e740; candidate helper plus writers f1d2ea09. Controlled snapshot and component inputs (not a full app/SQLite test) exercised both BytesIO and a real rolled-over SpooledTemporaryFile. Two ZIP clocks were 1700000000 and 1760000000. Parent 0/4 stable, candidate 4/4 stable; all 17 transcript members (English/Greek exports, summary, highlights and warning) and 18 batch members (mixed success, missing saved record, acquisition failure, warnings and report) were byte-identical after extraction across parent and candidate. All CRC checks passed and all compression types remained DEFLATE.

| Archive | Parent first SHA256 | Parent second SHA256 | Candidate both SHA256 |
| --- | --- | --- | --- |
| Transcript | 42d787748fb9f7b7aea538488cb77fdb3cb8734d1ee30f3c7907e0888ebaf11f | 57209e566b9115006caeb918bd20ab67011e878e295e61be7e1ccab9fc6cd7ce | 50e5d1d172db6b01960f78e00c39a0a7f394b778225b39ccdeed24e6097a9424 |
| Batch | a333c7193ee59d71ac4af8f9482d6be272b538402b7cdf3da49bfeea50fb7fdd | 21748bb01c4e436184b1f426936012bb3c8cbf02b87631bd3639ac06d99c29e1 | de6845a4846de7e73b36c2d4f111cde70a33754a46b0cfdb1a9e1e7bc3e2bb0e |

Added three deterministic full-app API/SQLite regression cases covering live job, durable library and mixed batch archive downloads, with independent fake ZIP clocks and cleared in-memory state where relevant. These new integration tests are **not** claimed as locally run: direct Git DNS failed and full repository/dependencies were not present in the local container. The existing failed strict browser regression is unchanged. No fresh native speech/translation inference, real provider acquisition, full browser or full archive-install qualification claimed for this candidate. No redundant expensive hosted matrix dispatched. Verify exact candidate with existing focused browser/API workflows before advancing feature branch. Stable branch unchanged, version 0.3.0, all release gates remain in force.
