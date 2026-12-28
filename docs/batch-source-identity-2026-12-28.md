# Batch source identity — 2026-12-28

Parent: 4447a74fc17457fb4e73ff656c338af79fd29fbc; draft PR #2 feature head c7d4f84478a0a70a7ed22924048cf0a30544b9f7.

## Observed failure and fix

An independently saved same-ID record with a different source was admitted as a successful batch item and exported under the wrong recording's journal entry. Reproduced using SQLite source changes, actual FastAPI requests, ASGI lifespan recovery, and controlled media worker inputs. Check exact source text in journal projection, acknowledgement (under the database write transaction) and recovery. Reject mismatched identity without deleting or modifying the saved transcript, preserve unrelated warnings, do not misreport a source mismatch as removal. Keep existing damaged-journal handling where original source cannot be decoded. No provider policy or release criterion changed.

## Evidence

- Recovered source archive from artifact 17728649153; nested SHA-256 ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc (manifest commit 4fd493d84dce8eeb241f908f851e5e0c1633604e).
- Reconstructed and verified whole exact parent app.py (494b7ee4b189e36a2c6f4af478f2276deb6c9af1), batch_store.py (5b771cf7a863d49ad21880afc4a8d99df51b480b), library.py (bcfedd926cab246298d6ae49d60abbbb55810073), library_backup.py (d93769ccb527f7e785aa8bf1d2b203b1134c366d), source_highlights.py (1abff52cbde71e464d3d408fb76296b96a5d0b40), sources.py (c1199acfefd7ab5af8b28e64acde16800f4af1b7). Other surrounding files are historical.
- Parent targeted integration: 145 passed, 2 skipped, 24 subtests; parent five new regression cases: 5 failed in 0.85s. Candidate initial five: 5 passed. Added unrelated journal-warning case, then 73 passed (6.64s) in combined recovery and damaged metadata suite.
- A broader batch test attempt timed out with failures. Isolated 26 failures to historical synthetic fixtures without the production transcripts.source column or table. Three exact-current test files updated only to supply that production schema; existing assertions retained.
- Final command: python -m pytest -q tests/test_batch_ack_identity.py tests/test_batch_ack_text.py tests/test_batch_library_link.py tests/test_batch_source_identity.py tests/test_batch_item_metadata_damage.py tests/test_batch_recovery_regressions.py tests/test_batch_recovery_rollback.py tests/test_batch_saved_record_recovery.py tests/test_saved_before_ack_cleanup.py tests/test_terminal_batch_recovery_cleanup.py --tb=short
- 159 passed, 2 skipped in 6.94s. Includes six new source-identity cases. The entire broad suite has not been rerun to completion.
- Tested candidate app.py d37cf545eba98cbfad5abf4ec6047f0dc2798afd; batch_store.py 16f6356ce5103c609a36f9a9e95d996726f0c75e; new tests a32e125b02bcb3a3e36a46b1b5c0bc0bf7b43bb7. Three fixture blobs: 7e9f0424f2a4d80cbed5af55d31b210e5145421b, 78173c6ab396ee7cedee5d0a57e21f6b10bdc543, 601e38c64cdbd5049284fcd1bc108d3100bf37d0.

## Limitations and continuation

Exact source-string comparison, not semantic URL alias equivalence; no new provider routes. No live speech recognition, real provider fetch, full dependency qualification, native browser or packaged installation evidence. Hosted draft job 159211952554 (run 51499765927) again returned HTTP 404 BlobNotFound when requesting logs; four draft push workflows failed with unverified cause. Native dependencies unavailable locally. Version remains 0.3.0; no release gates closed. Continue complete current-source integration and native workflows.
