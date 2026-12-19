# Sentence-aware translation fragmentation and exact whitespace recovery — 30 November 2026

Parent: `fd8831a040e3ad03410447e77e0275c4ecc4d749` on `feature/linkscribe-v03-reliability`, draft PR #2. Version remains 0.3.0.

## Failure reproduced from the exact production artifact

The exact-head independent QA run [46347132400](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46347132400) used Ollama 0.40.12 and the unchanged `qwen3:4b` Q4_K_M model (digest `359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7`).

The retained language artifact was `15345098902` (ZIP SHA-256 `3ccbdd00326761c464191bb3d382cb62b803b5a01544521ce7ab06719cfa94c2`). It completed all 12 frozen evaluation cases but failed the language gate: 4 automatic passes, 4 review flags and 4 errors. Semantic quality remains unreviewed at the report level.

Inspection of the actual request/response pairs exposed a production fragmentation defect:

- Long English-to-Greek source was split after the incomplete phrase `A separate donation `, then the next request began `was 3000 sats...`. Another boundary split `Nikos also explained the local ` from `processing arrangement.`.
- Long Greek-to-English source was split after `She had lent it to the `, with the next request beginning mid-sentence at `βιβλιοθήκη...`. The model then produced `he hadn't given it`, changing the pronoun. A later request contained only `The transfer of the box and not the purchase of the books.`, and the final request began mid-sentence with `στο παράθυρο...`.
- The application reassembled translated fragments with `" ".join(...)`, replacing original paragraph breaks, tabs and other whitespace with ordinary spaces.

These are not merely poor model choices: the exact request text shows that the application handed the model incomplete sentence/quotation fragments and then discarded the original separators.

## Production correction

The translation fragmenter now chooses boundaries in this order when the boundary fits within the existing serialized byte budget:

1. Blank-line paragraph boundary.
2. Complete sentence boundary, including closing quotation marks.
3. Clause boundary.
4. Word boundary.
5. Character fallback for unbroken tokens.

Common English and Greek abbreviations and decimal punctuation are not treated as sentence endings. Every source character remains in exactly one fragment and the serialized source JSON budget is still checked against the actual encoded bytes.

Both JSON and dedicated plain-text translation paths now send only the non-whitespace fragment core to the model, retain each fragment's original leading/trailing whitespace, and concatenate translated cores with those exact separators. This preserves paragraph breaks and prevents a sentence-ending space or newline from being invented, duplicated or lost. Original segment timestamps, speaker labels, source dictionaries, model selection, request schema, output limits, decoding settings and provider policy are unchanged.

## Local verification

The deterministic helper harness passed 26 checks covering lossless byte-bounded splitting, English/Greek text, combining marks, emoji, control characters, sentence/paragraph/quoted-sentence boundaries, and exact whitespace reassembly.

The repository regression suite adds explicit paragraph, sentence and quote-boundary tests plus exact-separator tests for both JSON and dedicated plain-text paths. Exact-head hosted tests and a fresh real default-model evaluation are required before this checkpoint is treated as verified.

## Exact-head parent status and remaining limitations

At parent `fd8831a040e3ad03410447e77e0275c4ecc4d749`:

- Unit/API matrix and fresh Linux installation passed.
- Real file upload → PyAV → Whisper Tiny → SQLite → exports passed.
- The independent real-model language job failed with 4 pass, 4 review and 4 error cases.
- The small bilingual smoke reported execution pass but `semantic_quality: unreviewed`; it is not language approval.

This change fixes source fragmentation and reassembly. It does not claim that `qwen3:4b` now translates accurately, repair all names/roles/ordinary word senses, validate summaries, approve speaker labels, or establish whole-machine resource limits. The next exact-head model artifact must be reviewed against the unchanged source and review criteria. No v1.0 gate is closed by this change.

## Follow-up regression found and corrected

The first exact-head run on `3eaa0a2` failed one pre-existing assertion in `tests/test_translation_models.py`. The old test expected the concatenation of model-input fragments to equal the full source, but the new implementation deliberately removes only each fragment's edge whitespace before inference and reattaches those exact separators after translation. The assertion was obsolete.

The test now checks the exact non-whitespace cores passed to the model, then reconstructs the expected translated segment by restoring each fragment's original leading/trailing whitespace. This keeps the test strict about source coverage and exact separator preservation rather than requiring whitespace to be sent to the model.

Local verification from the exact candidate source archive:
- `tests/test_translation_boundaries.py` + `tests/test_translation_models.py`: **141 passed**.
- A full local collection attempt could not start because this runtime lacks `yt_dlp`; no dependency install was attempted without network access.
- The hosted matrix on `3eaa0a2` reported the same single assertion failure on Ubuntu, Windows, macOS, Python 3.11 and Python 3.13 (1,128 passed and 54 subtests passed in the Ubuntu run before the one failure).
- Browser QA, fresh Linux installation and source-archive installation passed.
- Real upload and real-model jobs were skipped because the independent unit/API prerequisite failed.

This test-only follow-up is not a production-code rollback. The exact-head hosted matrix and fresh real-model evaluation must pass before the fragmentation checkpoint can be treated as verified.
