# Cumulative editor regression recovery — 2027-01-02 (Athens)

Continuation of e96201eff7f7abb53e2959c9f98636204edf7f47. The earlier broad test attempt was not green: 163 passed, 27 failed on a stale recovered archive whose batch store lacked UNVERIFIED_REMOVAL_ERROR and whose old fixture tables lacked source. Instead of weakening tests or changing production requirements, reconstructed exact files from the GitHub comparison between archive 149986a and the candidate. A second run yielded 196 passed, 3 failed; the remaining failures used the old metadata-edit fixture helper without the source column. Recovered that existing corrected fixture from the same GitHub revision.

Verified recovery blob identities:
- batch_store.py: 6b238670c982f7e6d77ffafb6d2310be4b47f31b
- library_backup.py: 4517b2baa82ddae7471ef3620678e58ad0ed4d53
- source_highlights.py: 10faa1ecf31204c01f67bff6c9a5c7733f3fa105
- tests/test_library_core_mutation_damage.py: e0a7caf88a994a3f944deed37cfc2432a6b099e6
- tests/test_metadata_edit_damage.py: 7466bf154715d4e0e92faeb8c8e6400a07d84116

Final local command:
```
PYTHONPATH=. python -m pytest -q tests/test_editor_mutation_source_fingerprint.py tests/test_editor_mutation_source_routes.py tests/test_library_revision_clock.py tests/test_library_duplicate_json_keys.py tests/test_library_core_mutation_damage.py tests/test_generated_enhancement_admission.py tests/test_metadata_edit_damage.py --disable-warnings
```

208 passed in 3.44 seconds (5.25 seconds wall; 167100 KiB peak test-process RSS). These are selected real SQLite and isolated HTTP regression checks, not full-tree qualification. The new route tests exercise extracted exact handler logic with local dependencies and same-language generation, not native ASR/model execution. No new production or test changes were needed for this recovery; this commit records the expanded verification of the already-published candidate. Neither earlier failed run is counted as a pass. Full browser, real speech/model, bilingual semantic, provider and installation/resource release gates remain open. No version or acceptance changes. Preserve draft PR #2 and the existing branch history.