# Source highlights: lower context allocation overhead — 2026-11-29

Parent 867950245cff37b185980743a69fcc453e80af08; draft PR #2; version remains 0.3.0. Read V1-RELEASE-GATES.md and the newest backup-ambiguous-input evidence. Parent PR platform workflow 46205846909 completed successfully.

## Implementation

Previously every candidate retained the union of its own and neighboring passages' feature sets, including candidates never selected. Retain only the context passage bounds and update the selected-term set from the original features for each winning candidate. The ranking, tie-break, novelty, source fingerprint, selected text, timestamps, size limits and warnings remain unchanged, including fallback when adjacent context exceeds the excerpt limit.

## Verification

Actual source recovered from candidate ZIP artifact 15278988794 (2ee8bdd). Parent source_highlights.py and both existing test suites and both frozen highlight fixture blobs match the recovered files. Surrounding application code is from the older artifact; not a full exact-parent integration claim.

    python -m pytest -q tests/test_source_highlights.py tests/test_highlights_context_memory.py tests/test_highlights_integration.py

27 passed and 24 subtests passed in 3.05 seconds. Both previously used frozen English/Greek highlight corpora (six development and four validation cases) retain exact complete canonical output hashes; the mixed-language oversized-neighbor regression also matches the unmodified parent. Integration tests exercise actual SQLite, HTTP and exports with controlled source/model inputs. No new model or provider requests or fresh held-out language validation.

## Measured resource comparison

Separate local Python processes, PYTHONHASHSEED=1, same 6000 synthetic segments (648000 text UTF-8 bytes, 5999.8 seconds), 12 distinct terms per segment, tracemalloc started after constructing input and stopped after selection. Output validation after measurement. Before: 18186228 peak bytes, 3.244 seconds. After: 11034456 peak bytes, 2.812 seconds. Both selected 13 segments; canonical result SHA-256 efd4cbd4737827d4bedd7b03ce4115603752fab44079e46803114fb6d4382966. Approximately 39% lower peak traced allocation; not RSS, not actual speech, not a whole-machine resource pass. Single timing sample, not a general speed claim.

Reproduce using synthetic() and digest() in tests/test_highlights_context_memory.py, import the parent and candidate selector separately, and wrap select_highlights with tracemalloc.start(), perf_counter(), get_traced_memory() and stop(). The tested module blob is b8a6973bfe55dc4b8cf055eeac2001a86272d6ef; regression test blob 1436721df7866aba06d56463420a427b074505a9.

Full exact-checkpoint hosted testing remains pending. Translation, summary meaning, acoustic recognition, restricted provider acquisition and whole-machine resource gates are not approved. No gates are changed.
