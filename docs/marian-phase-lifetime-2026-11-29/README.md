# Native translator phase lifetime — 2026-11-29

Parent 1e945afff2c510aa2e309001c3c511b45fd208da, draft PR #2. Read V1-RELEASE-GATES.md and highlights-context-memory-2026-11-29/README.md. Parent platform run 46215265885 completed successfully. Version remains 0.3.0.

## Failure and repair

The optional Marian backend retained its native engine and tokenizers in a one-entry LRU cache after application translation, including failure. The app has a single-worker pool and releases audio models before text inference; retaining the native translator across subsequent summary/audio stages defeats that separation. The application enhancement boundary now clears the Marian cache and collects cyclic references in a finally block after translation. It retains the cache throughout one translation phase; direct model-evaluation helpers and model setup are unchanged. Subsequent application phases reload the engine from the existing verified disk cache. No decoder settings, model identity, text or acceptance criteria changed.

## Verification

Recovered candidate artifact 15275590897 (17538a9), reconstructed the subsequent speaker-context changes to enhancements.py and verified all seven relevant source/test blob identities against the exact parent before editing. Both new success/failure regressions reproduced a retained cache entry on the unchanged parent. After the fix:

    python -m pytest -q tests/test_marian_translation.py tests/test_translation_boundaries.py tests/test_translation_identity.py tests/test_translation_scripts.py tests/test_enhancement_robustness.py

186 passed in 2.69 seconds. The success regression verifies collection of a cyclic synthetic engine using a weak reference; failure verifies cache eviction and original-source preservation, not immediate collection of exception traceback references. This is actual application enhancement code with controlled inference and no native model execution. It does not measure native RSS, allocator behavior, reload overhead, translation meaning or whole-machine resource limits. No new hosted experiment is launched beyond ordinary PR CI.

Locally tested candidate blobs:
- marian_translation.py 9fce3bfe615b6474a0605bf16099c12ec033834d
- enhancements.py 3c1bab97a2404a7f59fdac4e4cddd48a7f9943eb
- tests/test_marian_translation.py a7306dd741085201d3363d842857f34c47c6855e

Real native recognition/translation/summary quality, provider restrictions, broader speakers and whole-machine resource fit remain release blockers. No fresh validation cases were opened.
