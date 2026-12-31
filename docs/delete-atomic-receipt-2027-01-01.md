# Atomic library deletion receipts — 2027-01-01

## Baseline and release criteria

Read docs/V1-RELEASE-GATES.md (blob 939a41ba141f53b354abf9daa5e8012d5be1564b), including the explicit acceptance gates, and docs/offline-install-environment-identity-2026-12-31.md. Draft PR #2 remains at c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Continue from cumulative review parent a8240da9ceb5fcdb649e00be14383bef30638399, not the older 002d8fc baseline. No release criteria, defaults, supported providers or version changed.

Recovered the user's links-source-149986a archive and verified its SHA-256 0d26b2b12bf9f63b8dfcd1b31896458c3d1a7721dad730813aaa78feae9982a0. Parent app.py, batch_store.py, library.py and sources.py were synchronized and checked against exact repository blob identities; other modules in the local archive were not all synchronized. This is scoped real HTTP/SQLite verification, not exact whole-tree qualification.

## Reproduced defect and correction

A DELETE transaction could report success and remove temporary exports while a SQLite BEFORE UPDATE trigger silently ignored its mandatory batch-journal update. A BEFORE DELETE trigger could instead misreport an existing record as absent. Trigger side effects could also alter other saved transcripts or batch history without detection.

The transaction now distinguishes a required receipt update from the intentional no-op for a protected terminal receipt, verifies both the direct deletion and required receipt, and rejects trigger-originated writes to the protected transcript, batch and submission tables. Integrity conflicts roll back the transaction; the API returns HTTP 409 with a readable message before in-memory or filesystem cleanup. Audit writes to unrelated tables are still allowed. This deliberately rejects database triggers that would write the protected tables, even if a particular trigger condition might not run. It is not a general defense against arbitrary corrupt database files.

## Local verification

Python 3.13, actual FastAPI TestClient requests and on-disk SQLite databases. New tests: parent 2 passed/5 failed, including actual deletion of a second record, altered sibling title, missing receipt and an incorrect 404. Candidate 7 passed in 0.65 s; test-process wall 2.63 s and peak RSS 152492 KiB. Checks compare complete transcript and batch tables and preserve the temporary transcript file on failure. Success, unrelated audit trigger and re-removal of a restored record with an existing terminal receipt also pass.

Combined command:
```sh
python -m pytest -q tests/test_delete_atomic_receipt.py tests/test_batch_live_deletion.py tests/test_batch_late_saved_claim.py tests/test_batch_ack_identity.py tests/test_batch_ack_text.py tests/test_batch_saved_source_type.py tests/test_batch_source_identity.py tests/test_batch_source_storage.py tests/test_batch_backup_write_integrity.py tests/test_batch_restore_ack_fence.py --tb=short
```
First combined attempt: 148 passed, 2 skipped, 7 failed because the recovered archive's older test_batch_backup_write_integrity.py fixtures omitted journal_position. Recovered the already-published parent fixture (blob 41d84f4691f849eba549d64f15970c69781ad966), without changing it in this commit. Rerun: 155 passed, 2 skipped in 3.80 s; wall 5.73 s, peak test-process RSS 162192 KiB (158.4 MiB). These measurements are not whole-machine or transcription limits.

Exact candidate tested blobs:
- app.py: 9ded253e000866441ed8049d82d94fc69a2207e4
- batch_store.py: 2e7fb1f3cbd2fd0727b2aaf26df6b533ef188240
- tests/test_delete_atomic_receipt.py: 449133be9e083e3e503f785aa5ee7c819601b8bd

## Blockers and next work

Direct repository git access failed DNS. The fresh faster-whisper dependency download returned no matching distribution in this environment, and the hosted qualification log returned HTTP 404 BlobNotFound. No blind workflow rerun. No native speech recognition or fresh Ollama inference, browser/installer qualification or full exact-tree integration claimed. Next priorities remain recovering exact runtime sources and running real bilingual media, link, batch, browser, installation and resource gates. Keep version 0.3.0 and draft status; no v1.0 gate closed.
