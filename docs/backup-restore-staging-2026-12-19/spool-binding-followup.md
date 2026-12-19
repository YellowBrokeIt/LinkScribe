# Restore spool binding validation — 2026-12-19

Integrated parent cfe0c1be491b2c3c0e6c54e5a64bd50c4ae2222c into feature/linkscribe-v03-reliability with a non-forced expected-head update from fac62d9138123303db9e113718c0263970f1dcf6; both branch and PR #2 confirmed the new head. The exact parent archive (artifact 17320229424) was recovered and both staged production and test blobs reconstructed with exact matching Git hashes. Independent targeted suite: 258 passed. A broader local regression attempt was interrupted by the tool's 45-second limit, not counted as a pass.

Newly reproduced problem: valid JSON in a damaged temporary spool could reach SQLite as unsupported parameters, wrong arity, nested bindings, unpaired Unicode surrogate, or an overflowing integer. Six of eight new fault injection cases failed with actual sqlite3.ProgrammingError, UnicodeEncodeError or OverflowError rather than the structured BackupError. The transaction still rolled back, but the API could return an unhandled 500.

The correction verifies the 13-value binding shape, text encodability and finite float timestamps before passing a staged row to SQLite. Existing full-spool digest verification and single transaction rollback remain. Ordinary database errors are not disguised as validation errors. The eight injected failures now all produce the intended BackupError, remove the temporary file, and preserve the live library. Existing SQLite trigger rollback remains covered.

Actual Linux Python 3.13.5 verification:
    python -m pytest -q tests/test_restore_staging.py tests/test_backup* tests/test_streamed_backup.py tests/test_restore_upload_stream.py tests/test_refresh_speaker_plan.py
277 passed in 7.42 seconds. Both speaker plan bindings refreshed with the checked-in refresh function, only library_backup.py SHA-256 changed. Production blob e3bec7cfb20b5fcc6e5439501119f9fa130e1619; test blob 0a14754a0bb8086730f24bffdbbe3425605a1f6d. No hosted or fresh native model inference claimed for this candidate; no resource rebenchmark performed, and UTF-8 validation incurs an additional per-value encoding pass. The fault injection tests do not represent actual physical disk corruption.

Stage on a separate branch, preserving current integrated head and its hosted verification. Language meaning, live-provider access and whole-machine resource qualification remain unresolved; no gate weakened. Version remains 0.3.0.
