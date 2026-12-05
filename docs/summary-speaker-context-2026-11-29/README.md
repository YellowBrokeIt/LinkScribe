# Speaker context in summary requests — 2026-11-29

Parent 5c5d7b52bcc4ce8a58c8a88d0c2fa3479654d2fd. Draft PR #2; version 0.3.0. Read V1-RELEASE-GATES.md and latest deletion evidence. Parent platform workflow 46190983034 succeeded on Ubuntu, Windows and macOS.

## Defect and correction

Summary source construction discarded every speaker label even when acoustic speaker labeling had already run. Consequently the summary model could not use that supplied attribution. Added the existing speaker annotation to the source prefix (JSON-escaped, including Greek labels and embedded punctuation/newlines). The exact prefix is included in the existing 3200-byte request budget and repeated on every split fragment. Validate all labels before inference. Missing labels retain the original unlabeled source format. The prompt treats labels as annotations, not instructions, and requests preservation of relevant attribution without inferring identity or assigning uncertain/unlabeled speech. No schema, model default, timestamps, original transcript text, or quality acceptance criteria changed.

## Local evidence

Recovered source artifact 15278988794 from 2ee8bdd; the three modified source/test blobs are identical at the current parent as verified by GitHub blob SHAs: enhancements.py d5d117015d7cd9e29830ae8b462deef117b05205; tests/test_summary_boundaries.py fbf53ded040c9d030b76a9bb2e31b7645c7d63ad; tests/test_summary_prompt_contract.py 622fb865b36c82f7d3c9d79b2a17e551b1d6e224. Three new cases failed on the unchanged source (missing label, two invalid-label inputs), one unlabeled compatibility case passed. After correction all passed.

    python -m pytest -q tests/test_features.py tests/test_model_lifecycle.py tests/test_enhancement_robustness.py tests/test_translation_boundaries.py tests/test_summary_boundaries.py tests/test_summary_prompt_contract.py tests/test_summary_memory.py tests/test_translation_identity.py tests/test_translation_scripts.py

259 passed in 4.26s. This run used actual modified source and earlier artifact surrounding files, not the complete current parent tree (the parent changed app.py and browser code, not the three modified files). Local HTTP tests and controlled model responses verify transport, chunk budget, unchanged text, original timestamps, label retention, and cleanup. Native Ollama/model unavailable in local runtime; no actual inference or claim that generated summaries now preserve attribution. No fresh validation set opened. The full hosted suite and actual speech/summary workflows remain necessary. Previous generated-language failures and all release gates remain open; provider restrictions respected.

Tested Git blob SHA: enhancements.py ac04cfd9e0078a185b13955dae771aad6ac5d714; tests/test_summary_boundaries.py a9c1581e64988c842665fdf2db93b6109c75c97e; tests/test_summary_prompt_contract.py c283d826c092b1c2694f67295a41796f32e8305b.
