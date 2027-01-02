# Atomic library writes — 2027-01-02

Parent `07992bda7903a60f7c2276f4710dff58aea2dc52`; draft PR #2 head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Read V1-RELEASE-GATES.md and docs/weekday-clock-padding-2027-01-02.md. No version, model, provider or release-gate change.

## Reproduced defect and correction

Initial transcript inserts and saved highlight/translation/summary updates could return success when a local SQLite BEFORE trigger ignored the write; another trigger could delete or modify an unrelated transcript. Reuse the existing protected-write authorizer used for ordinary editor mutations. Check exactly one affected row before returning a successful write/revision. An ignored statement rolls back preceding audit writes; protected writes from direct or nested triggers are rejected, while ordinary unrelated audit triggers remain permitted. New recording save failures propagate rather than acknowledging a nonexistent library row. This is a persistence safeguard, not a model-quality change.

## Local verification

Recovered the user's existing 46,007,793-byte source archive at 149986a900eb08ef6ac1b7480ac434b1ad2a2a45. Compared the repository directly with the parent (71 commits ahead, 0 behind, 181 changed files). Replayed exact GitHub changes and checked full Git blob identities:
- library.py parent 16847cf96d5cc51b375b1d36b34309df44e17f92; candidate 7feb35a384c088047521912c3bd9c3068afb1756.
- source_highlights.py 81566d47c3169377b51d4469bb9305e6c88e7651
- sources.py ef2331d65c6605f4e151da9bc6bd6a2bd9bd6714
- library_backup.py 4517b2baa82ddae7471ef3620678e58ad0ed4d53
- batch_store.py f3fcf7b4a86cba85e167a65fa234d76d72673c74
- tests/test_library_connection_lifetime.py 16264a0933101613f73c2286d149ceedf6f39240
- tests/test_library_core_mutation_damage.py e0a7caf88a994a3f944deed37cfc2432a6b099e6
- new tests/test_library_generated_write_integrity.py db93269aca702118b9e48470576dbecdf347e87b.

New real SQLite controls: parent 4 passed, 12 failed (expected conflicts not raised); candidate 16 passed. Success controls verify persisted Greek transcript, English translation, chapters, highlights, speaker labels, revision receipt, audit row and actual archive creation/restoration into a different database. All rejected writes preserve the original target and peer; the ignored audit write is rolled back.

First combined attempt: 370 passed, 25 failed, 24 subtests passed (older archive batch_store lacked UNVERIFIED_REMOVAL_ERROR). Second attempt with exact batch_store: same counts, stale fixtures lacked source column. Restored exact latest fixture files as above; no test criteria changed. Final command:

```sh
/usr/bin/time -v python -m pytest -q tests/test_library_generated_write_integrity.py tests/test_library_revision_clock.py tests/test_library_revision_admission.py tests/test_library_core_mutation_damage.py tests/test_library_connection_lifetime.py tests/test_library_core_metadata_damage.py tests/test_library_search_cache_damage.py tests/test_library_greek_tonos_search.py tests/test_backup_restore_admission.py tests/test_backup_integrated_roundtrip.py tests/test_source_highlights.py
```

395 passed, 24 subtests passed in 21.05s. Process wall 26.36s, max RSS 159468 KiB, exit 0. Existing unchanged test files from the ancestor archive; selected changed fixture files and production modules restored and checked. Not a complete checkout or fresh whole-app execution.

## Outstanding limitations

Direct git ls-remote failed DNS resolution. Native speech modules faster_whisper, av, ctranslate2 are unavailable; attempted pip install of faster-whisper returned no matching distribution. Exact PR head workflows 51499775348, 51499765913, 51499765877, 51499765900, 51499765927 failed; Ubuntu job 159155279324 returned HTTP 404 BlobNotFound without steps/logs. No redundant hosted rerun requested. Controlled derived content is not actual ASR or AI translation, full browser/native integration or resource qualification. All remaining release gates remain open. Separate review branch avoids overwriting the ongoing feature branch and draft PR.
