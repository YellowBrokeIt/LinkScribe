# Recovered real execution evidence — 2026-12-27

This is additional evidence, not a release-gate change or a new candidate build.

- Recovered source artifact: GitHub Actions run 51490212756, artifact 17728649153, commit 4fd493d84dce8eeb241f908f851e5e0c1633604e. Outer ZIP SHA256 25a690b37fc0d68bcd4a869645a1e4ed585d7e182344666dec5aa866ed8247a4; inner LinkScribe-candidate-source.zip SHA256 ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc (verified against manifest). Checked archive paths and extracted in isolation. Comparison to code checkpoint 36be9121e5bd668e471d862573dd1d8a88f644fd showed 73 commits behind, zero divergent commits. Not the current source, not a released installer.
- On the recovered ancestor, app imported and ASGI returned 200 for / and /api/library. The latter returned an empty page. Ran real maintained API/SQLite backup, edit, search, pagination, restored-edit and batch recovery tests in Python 3.13.5, FastAPI 0.128.2, Starlette 0.50.0, pytest 9.0.2:

```sh
python -m pytest -q tests/test_backup_validation.py tests/test_backup_temporal_alignment.py tests/test_library_edit_conflicts.py tests/test_library_greek_search_fold.py tests/test_library_paging.py tests/test_restored_library_edits.py tests/test_batch_recovery_regressions.py tests/test_batch_recovery_rollback.py
```

Actual result:

```text
........................................................................ [ 65%]
......................................                                   [100%]
110 passed in 12.71s
```

Raw log SHA256 4622db7dafe52b9951939366b51802ef0a36f8e128d2ac5f41c27f3eb503ea1c. These are ancestor-only results, not current full browser or inference qualification.

## Real model evidence recovered independently

GitHub Actions artifact 17729128077, ZIP SHA256 7d935a0e55b1bde9c132543a016ed4522c843780c0378a1becf6e6b7eb9e33b7, contains integration.json, translation-evaluation.json and ollama-server.log. The evaluation identifies clean commit 4fd493d84dce8eeb241f908f851e5e0c1633604e. All four recorded source hashes match the recovered files (enhancements.py, marian_translation.py, tests/evaluate_translation_quality.py and tests/fixtures/translation_quality_cases.json). The integration result was PASS on both directions with semantic_quality explicitly unreviewed; the separate complete 12-case translation evaluation had 10 automatic pass / 2 review / 0 error, also explicitly unreviewed.

Actual outputs show why automatic pass cannot satisfy quality gates:
- dev-el-en-people-and-roles: Nikos rendered as Nick (review flagged).
- holdout-en-el-quoted-instructions: "read" rendered as present-tense "διαβάζει", request rendered "πρόταση", even though automatic pass.
- long-en-el-community-archive: "local archive" rendered "επικοινωνιακό αρχείο", and "neither amount should be silently combined" rendered as "οι δύο ποσόι δεν θα πρέπει να συνδυαστούν ακίνδυνα με το άλλο" (meaning and fluency defects); automatic pass.
- long-el-en-library-meeting: "they would compare again" rendered "it would again compare"; automatic pass.

These are observed historical model outputs, not fresh inference or exhaustive human adjudication. Keep the unreviewed/failed-quality status and original thresholds. Future runs should compare the exact current candidate with these archived responses and rerun true model evaluation when native dependencies are available. The recovered archive enables real backend tests on a known ancestor without rerunning hosted CI, but must be advanced and verified against current blob identities before claiming current coverage. No provider restrictions bypassed, no release gates closed.
