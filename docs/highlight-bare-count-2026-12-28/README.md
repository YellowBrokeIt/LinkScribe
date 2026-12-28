# Bare additional-count highlight context — 28 December 2026

Parent: 07191ef9f554404feefcc67c2392749bc7447e4c. Draft feature: c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Latest continuation: PR #2 comment 8148626692. Read V1-RELEASE-GATES.md, including the separate source-highlight and model-quality gates. No version, default model, cap, provider rule, schema or acceptance change.

## Reproduced defect

The existing dependency detector handles article-bearing count references but not the common Greek bare "Άλλοι τρεις" or English "Another three". The exposed development source summary-long-el-photo-archive used in the retained 24 December model evaluation contains a confirmed-two versus interested-three contrast. Splitting its exact original source turn at the first sentence boundary (synthetic cue timing, not a new native ASR run) made the parent select [3,4] and [15,16,17,18,19,20], omitting the confirmed-two cue at 14 while displaying the interested-three cue at 15. The real HTTP Markdown export also omitted the confirmed count.

The correction recognizes explicit bare additional/remaining-count openings with the existing count vocabulary or decimal digit test. Ordinary noncount openings are not newly grouped. Existing accent-folding behavior for Greek "Άλλα/αλλά" is unchanged. The candidate selects [3] and [14,15,16,17,18,19,20]; both count cues are in the same contiguous excerpt, retaining the previous ranking anchor, dependent permission-change turn and complete closing interval. Selected UTF-8 bytes: 5509, within the unchanged selection budget. Source words, timestamps, labels and fingerprints are preserved; no generated claim or broader semantic coverage is implied.

## Local verification

Recovered source ZIP artifact 17728649153 at 4fd493d84dce8eeb241f908f851e5e0c1633604e. Actual archive SHA-256 ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc matches its manifest. Applied exact GitHub compare patch to source_highlights.py; reconstructed parent blob a189f1374aec42d5f0f959628e13960835aea84e matches current cumulative head. Development fixture SHA-256 0b241fc12d8a86e4fab50ecb8a3371588c6e8bc67754c782fcc5ef996001c830 and Git blob 970a57b0261e45ccaac00b152f86be94ed9ec9e1 match. Surrounding HTTP app, library and backup modules came from the historical archive, not the complete cumulative head.

Final identical focused suite: parent 6/13 (7 failures), candidate 13/13. The initial negative test for "Άλλα θέματα" was corrected because it assumed a change to the preexisting accent-folded conjunction behavior; final parent and candidate used identical tests. Combined selected regression suite: 113 passed, 24 subtests passed (4.75 s). This exercised source selection, UTF-8 bounds, exact-source admission, actual FastAPI TestClient library Markdown/JSON/ZIP downloads, SQLite and restore into a separate database. No native recognition or new model calls, no fresh validation holdout consumed.

Reproduction:
python -m pytest -q tests/test_highlight_bare_count_context.py
python -m pytest -q tests/test_source_highlights.py tests/test_highlight_count_context.py tests/test_highlight_middle_context.py tests/test_highlight_priority_rescue.py tests/test_highlight_closing_context.py tests/test_highlight_notice_integrity.py tests/test_highlights_context_memory.py tests/test_highlights_integration.py tests/test_highlight_speaker_presentation.py tests/test_highlight_bare_count_context.py

Candidate source blob 1abff52cbde71e464d3d408fb76296b96a5d0b40 and test blob cd304c8f673cdba4d4617973d13107f5110991e4 match locally executed files. Direct Git DNS failed; renewed hosted Ubuntu job 159155279324 log request returned HTTP404 BlobNotFound. No redundant hosted execution. Full current application integration, actual native and bilingual inference, provider and package qualification remain open; version 0.3.0.
