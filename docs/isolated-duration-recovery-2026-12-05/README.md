# Isolate elapsed-duration translation recovery — 2026-12-05

Parent: bfced58a7c411ae50942e9ec18c504324e6c6ab4; draft PR #2. Source archive artifact 15920903705, inner ZIP SHA256 919435c2f074f5026c53c82543bf48d1413a70a68d135a8d673914ba4f031af2, manifest exact head verified.

## Actual independent QA

[Run 47493688212](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47493688212): both Python API jobs, fresh Linux installation and real upload/PyAV/Whisper/SQLite/exports passed; translation and summary jobs failed. Separate platform, browser and archive workflows passed. Translation completed all 12 cases (7 automatic passes, 4 review, 1 error). Actual dev-en-el-transcript-terminology first response preserved the storage/recording distinction but converted the elapsed 12 minutes into a start delay. The one full-batch retry copied both source English entries verbatim, so the existing elapsed-duration recovery check rejected it.

Translation artifact 15922670883 ZIP SHA256 dec8e4148ee3c0cba3acc929fe0f9ea8a001f494972f56ccee2729cf124d1162; translation-evaluation.json SHA256 287ea5a9d3a763eecae807ff516a6183d1784a4ec016038b3b971b463daac409.

Summary artifact 15922342801 ZIP SHA256 94b8acde3ea327ce85ffe27036b756a7617c171ff59d5379407ae56af00a47e0; summary-evaluation.json SHA256 0322c8c8e6e0de8e8bd9f1780749a415fd0eff6c2b312ab383d101f800b7312e. Five of six structural cases passed; long Greek failed after 1227.498 seconds, at final 240-second synthesis deadline. Final prompt had 2440 tokens; server reached 2048 tokens processed after 90.92 seconds and 755 generated tokens before HTTP500. The earlier 1241-byte reduction also discarded both the volunteer distinction and the corrected event date. No memory exhaustion established. The prior short-selection deferral avoided its targeted bad reduction but did not solve these failures.

## Implementation and verification

For duration-only inversion, isolate only affected whole entries when all neighboring entries pass existing per-entry validation. Explicit English repeated positive/negative storage contrasts require evidence of the original recording and at least two storage verbs before retaining their translation. Other uncertain explicit contrasts, fragments, competing recovery defects and damaged neighbors retain the existing full retry. A single isolated entry uses raw source text and a strict one-item JSON output array. Multiple affected entries preserve order; remap required duration pairs before validation and reassemble at original indices. All final guards, shared single recovery budget, schema limits, resource limits and model settings remain.

Local exact-source regression replay: parent first/retry message arrays and schemas matched the actual retained requests 2/2; the actual copied reply was rejected. Candidate first request matched exactly; changed retry accepted a synthetic correct duration response, preserving the original neighboring translation and metadata. Decoded UTF-8 message-array JSON shrank from 2981 to 1655 bytes (not a token/runtime benchmark). 1004 selected translation/summary tests passed in 6.31 seconds, including 11 new focused controls. Full local collection blocked by missing yt_dlp; not a full-suite pass. Tested blob SHAs: enhancements.py 6381f0b3e1d0d8210972b2a8627afb1a59f054f9; tests/test_translation_duration_isolation.py 96a71151c85619ef87cdb76e41e4ee1c310bb9d5. Release-gate blob unchanged b32d941725ec527e030baf0276b585168cb8ce22.

## Limitations and next work

The new path reduces unrelated context but can retain a neighboring translation with undetected semantic errors; the actual neighboring Greek sentence has awkward grammar. The conservative admission checks are not a semantic certification. The corrected duration was synthetic, not new model inference. Fresh exact-head evaluation remains necessary, and long Greek summary fidelity and runtime remain open; the latest actual reduction loses decision-critical facts despite structural validity. Broader permitted model alternatives, provider access and whole-machine resource fit remain unresolved. No release criteria weakened or closed, no version change.
