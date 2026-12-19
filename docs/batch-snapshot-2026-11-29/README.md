# Consistent batch journal snapshots — 2026-11-29

Parent 685263ba9894ccda8776d4b056cc640459f98dc3, draft PR #2. Read V1-RELEASE-GATES.md and marian-phase-lifetime-2026-11-29/README.md. Parent ordinary platform workflow 46219833950 completed successfully. Version remains 0.3.0.

## Reproduction and fix

A batch read used separate autocommit SELECTs for parent and children; a concurrent commit between those SELECTs returned a combination that never existed in SQLite. Recent and unfinished reads also reopened a connection for each batch. All three now use a single explicit read transaction and one connection, preserving the result shape, ordering, limits and existing write behavior. A subsequent read sees newly committed data. No network or model settings changed.

## Verification

Recovered source artifact 15275590897 and reconstructed subsequent edits to batch_store.py, library.py and source_highlights.py. Verified all three parent blobs against GitHub (9a71721133d2509d060522d9539ed550c9ab089f, 37233b6b363af52f26ac97204e23a617dc0c2e54, b8a6973bfe55dc4b8cf055eeac2001a86272d6ef respectively). New tests use real WAL SQLite, a separate writer, and a trace callback to deterministically commit between parent and child reads. On the unchanged parent three tests failed and one passed; after the change:

    python -m pytest -q tests/test_batch_snapshot.py

4 passed in 0.09 seconds. Includes subsequent fresh reads, Greek text and options preservation, ordering, missing batch and recent limits. The tests verify journal snapshot semantics and connection counts, not full HTTP/browser behavior, inference or runtime resource fit. Native speech/download dependencies are unavailable locally. Ordinary hosted regression verification remains required. No extra costly hosted experiment was started.

Locally tested blobs:
- batch_store.py 1ce51523e7235c342880923a338a67a07a15eee5
- tests/test_batch_snapshot.py 68379d35c75e9362bd4e46830e9bde7ad98357d3

Real bilingual quality, summary fidelity, provider access, broader acoustic accuracy and whole-machine resource limits remain open. No release gates or validation inputs changed.
