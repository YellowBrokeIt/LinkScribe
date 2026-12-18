# Bound dedicated translation assembly — 18 December 2026

Exact draft head 365cdc447131f9894eeb1f9c5bab628faee58d0b and staged parent 7c39fbd6f65bfd55d88e2ab0b928e3d02a32a99d. Read release gates and latest PR continuation record first. The previous permission sentence recovery remains staged and unchanged.

## Reproduced defect and correction

The dedicated local Marian translator admitted each model reply separately (16 KiB cap) but accumulated every reply before the application's existing 25,000-character final-segment check. Even an already-invalid translation kept processing remaining sentences. The new incremental per-segment counter uses the same character ceiling, counts translated text after local repairs, quote delimiters and restored whitespace, and raises the existing translation error before storing excess text. Independent segment budgets and successful exact-limit output are preserved. No model selection, input/output token bounds, batch size, provider restrictions or acceptance criterion changed. The application still independently checks final output and releases the native model in its existing finally block.

## Verification

Seven new focused pytest cases used extracted production translate_segments, _fragments, _sentence_units, _text_units and _translate_batch with synthetic tokenized native replies, controlled model loading and identity stubs for unrelated terminology repairs/localization. Parent 2 passed/5 failed (the expected error was missing); candidate 7 passed in 0.05 s. All constructed replies use the actual fragment admission path, and source metadata and exact quote/space boundaries are checked. With 40 sentences and existing eight-item batch size, the candidate rejects after the first native call instead of continuing all five. With two-item test batches it rejects on the fourth of five. These are synthetic over-expansion controls, not evidence that a specific real model produces these replies, and not measured real inference speed or whole-machine memory.

Local copied-function hashes (UTF-8, trailing newline) SHA256: parent 09e9f69f7d0d55e0374144b998e1e58d65471922ff0accbab648b18cd3914a0d; candidate f20d908f0383eb2e81240372ac6cc080444ad50a99d930b33f5eb1a17e0f35cd; combined fragment/sentence/quote/batch helpers 10e6f3274c76f3734c22d8cf7b7541362f6895fb0fd3ef5db6167e23781a0b8c. Test Git blob expected e9ddea68eb1d101c5c56c2b284d17e8dde2b750e.

Direct Git DNS unavailable; CTranslate2 not installed locally. Full module, application and actual model integration not executed. Existing staged review branch retained; no redundant hosted matrix dispatch. This is resource-waste prevention for an existing alternative backend, not a bilingual semantic quality fix. Broader translation, summary, source and speaker quality and resource qualification remain open. No version/gate change.
