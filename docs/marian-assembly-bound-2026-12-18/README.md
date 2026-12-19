# Bound dedicated translation assembly — 18 December 2026

Exact draft head 365cdc447131f9894eeb1f9c5bab628faee58d0b and staged parent 7c39fbd6f65bfd55d88e2ab0b928e3d02a32a99d. Read release gates and latest PR continuation record first. The previous permission sentence recovery remains staged and unchanged.

## Reproduced defect and correction

The dedicated local Marian translator admitted each model reply separately (16 KiB cap) but accumulated every reply before the application's existing 25,000-character final-segment check. Even an already-invalid translation kept processing remaining sentences. The new incremental per-segment counter uses the same character ceiling, counts translated text after local repairs, quote delimiters and restored whitespace, and raises the existing translation error before storing excess text. Independent segment budgets and successful exact-limit output are preserved. No model selection, input/output token bounds, batch size, provider restrictions or acceptance criterion changed. The application still independently checks final output and releases the native model in its existing finally block.

## Verification

Seven new focused pytest cases used extracted production translate_segments, _fragments, _sentence_units, _text_units and _translate_batch with synthetic tokenized native replies, controlled model loading and identity stubs for unrelated terminology repairs/localization. Parent 2 passed/5 failed (the expected error was missing); candidate 7 passed in 0.05 s. All constructed replies use the actual fragment admission path, and source metadata and exact quote/space boundaries are checked. With 40 sentences and existing eight-item batch size, the candidate rejects after the first native call instead of continuing all five. With two-item test batches it rejects on the fourth of five. These are synthetic over-expansion controls, not evidence that a specific real model produces these replies, and not measured real inference speed or whole-machine memory.

Local copied-function hashes (UTF-8, trailing newline) SHA256: parent 09e9f69f7d0d55e0374144b998e1e58d65471922ff0accbab648b18cd3914a0d; candidate f20d908f0383eb2e81240372ac6cc080444ad50a99d930b33f5eb1a17e0f35cd; combined fragment/sentence/quote/batch helpers 10e6f3274c76f3734c22d8cf7b7541362f6895fb0fd3ef5db6167e23781a0b8c. Test Git blob expected e9ddea68eb1d101c5c56c2b284d17e8dde2b750e.

Direct Git DNS unavailable; CTranslate2 not installed locally. Full module, application and actual model integration not executed. Existing staged review branch retained; no redundant hosted matrix dispatch. This is resource-waste prevention for an existing alternative backend, not a bilingual semantic quality fix. Broader translation, summary, source and speaker quality and resource qualification remain open. No version/gate change.

## Full-source and application follow-up

Recovered the actual source ZIP from workflow artifact 17254364154. The 3,927-member inner archive identifies exact draft head 365cdc4; SHA256 9f9963adfc150daf14fffdd3b4d535b5cd936ee6301c50e43aaad23fa4274d7f. Reconstructed the staged enhancements.py using the exact 7c39fbd patch. All six source/test Git blob hashes below match the staged repository; the extracted parent assembly and helper hashes above also match the actual original full module.

In the full production module, the seven focused tests again pass only 2/7 before and 7/7 after. Added a real FastAPI/worker/SQLite/exports/backup/reload regression with a controlled native engine and no actual audio recognition. It fails on the original at 5 calls rather than 1; the repaired app performs 1 eight-item batch, releases the native cache, retains source and durable warning, returns 404 for all four missing translation exports, serves all five original exports, and verifies a fresh-process SQLite read plus backup restoration in a separate process. The workflow is explicitly incomplete because requested translation failed. No relaxation of acceptance gates.

Exact staged local command: python -m pytest -q tests/test_marian*.py tests/test_translation_segment_bound.py — 136 passed in 4.64 seconds, including the new full-application test. Earlier initial full-module run: 135 passed in 1.76 seconds. Native CTranslate2 inference and full suite/hosted candidate remain unverified. These tests are not semantic quality or a whole-machine resource measurement.

Bound Git blobs:
- marian_translation.py: f8aef3541cc3bf0ff920aee19b952b69f5b6b599
- enhancements.py: 79fcb4678a4453dbc0cbef3d9113755898a0bbde
- app.py: 5fd2432168ac1208e548c9c990f8539d33423756
- library.py: 39e1979c891e4e8a2bb4ec0b6f37f43e8894e284
- library_backup.py: 6e82e6bc5052f1e0808b1e44c44473a7cf6b6fc9
- tests/test_marian_assembly_bound.py: e9ddea68eb1d101c5c56c2b284d17e8dde2b750e
- tests/test_marian_assembly_worker.py: b81ebcf70af46ad4d3fafd52c23bdfa072d272cf

No new hosted run dispatched; retain two logical staged changes (previous permission recovery and new native assembly bound) for a consolidated future check. Stable branch unchanged, version 0.3.0 unchanged.
