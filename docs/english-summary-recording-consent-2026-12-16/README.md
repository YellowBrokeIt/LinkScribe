# English summary: bounded recording-consent evidence — 2026-12-16

Parent and draft PR #2 head: `cc27bc56ff1e9e3078a9df98807e93536ae7bc5b`. Stable master `71812b370eeb49774a465331290442a817eeb49a`. Version 0.3.0. Read the acceptance gates; no gate is closed or changed.

## Native translation trial outcome

The isolated `ce8486654b6a982ddae3379a0ca2c74a0fb01e21` raw-line recovery [run 49743371119](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49743371119), job 153237081875, completed but exited 1. Artifact 16973469231 ZIP SHA256 `9e55ac3b70bbf76bc4a431f191cdc1d7ecb05e460158af92faf10513ed3a90df`, evaluation JSON SHA256 `7d0e2f3abc7a29483b0a8caec7870ac5c7efcda6480da7cc2fd753db71c30c7a`. Real pinned Qwen3 4B digest `359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7`.

- Object/time case now returned a complete translation after two inference requests (84.536 s), restoring the blue cable and folder, but the result still says “Αποδέδιξε μόνο το φάκελο στο Κοστάς” instead of returning the folder to Kostas; microphone and recording spelling are also degraded. Automatic review, not semantic pass.
- Long archive case still failed after eight inference requests (507.034 s). The final response omitted the requested-versus-granted permission contrast. Earlier accepted entries still contain mistranslated actors and tense, e.g. counted became “έλεγε” and brought became “φέρνει”. Source unchanged and no completed translation saved.
- Zero automatic passes, one review, one error in two exposed development cases; no fresh validation. Do not promote the isolated trial. Preserve it for review. No redundant retry or additional manual workflow dispatch.

## New production correction

Real parent English summary artifact 16971015207, JSON SHA256 `83fff99e077b9fd16e3461ae966ba6e0c3edcfa637284068dcc5b967909f9cb6`, contains an otherwise structurally successful 20-segment long board-game case. Its generated notes and final output omitted an explicit source limit: “No general permission to publish a full recording was agreed.” The model did not preserve the separate photograph permissions or unagreed donation either.

Source archive artifact 16969508792, exact inner ZIP SHA256 `16584e3a6d0d47a6c12d32367bde124530f446a93e2df8d2b1553c3e4b962d49`. Recovered source hashes match actual evaluator before-run hashes (enhancements.py fc17fd2d90eefc1723a2f0e5a4b64761e4776f82c6bf27eaada25f0de10501e5; evaluator 1371dcb9570db2b330e1f739ea2f17cdaf7202ea8701dd108f3a6266986c1bfe; corpus 0b241fc12d8a86e4fab50ecb8a3371588c6e8bc67754c782fcc5ef996001c830).

The existing English fact-mode path retains a unique, complete, explicitly scoped earlier denial of blanket consent as separately labeled verbatim evidence with original timestamp and speaker. It uses only remaining capacity of the existing combined 420 UTF-8 byte earlier-evidence allowance (296 -> 388 bytes in the actual case) and the existing 12000-character public summary limit. Earlier count and estimate evidence keep priority. No request/prompt/model/timeout/schema or inference allowance change; generated prose, key points, chapters and source untouched. Exact repeated or competing candidates, split turns, examples, quoted and incomplete sentences are excluded. This narrow matcher is not a general consent or semantic validator; the excerpt is evidence of an earlier statement, not an assertion that all recording is prohibited or a guarantee of current consent status.

## Verification

- Exact parent and candidate transport replay of the actual retained 12 requests (8 model, 4 unload), including equality of request bodies and timeout on every event. Both preserve source, chapter times and key points; parent reproduces the saved summary exactly (1003 chars); candidate appends only the 129-character labeled original source statement (1132 chars total). Independent QA rejects removal, changed timestamp, speaker, negation or object. Parent source lacks this evidence.
- The actual captured-response candidate projection passed real local SQLite save/load, Markdown/JSON/ZIP exports, validated backup and restore to a separate SQLite file, and byte-identical restored non-ZIP exports. No new native model execution claimed.
- 20 new focused controls; 84 combined focused controls passed, including existing count/estimate and persistence tests. All selected summary suites: 553 passed + 12 subtests in 5.83 s. Prior fixtures and request assertions retained; two projection expectations extended to assert the additional exact source evidence, with original count/estimate corruption controls preserved.
- Exact tested blobs: enhancements.py 037dcedb162388faeceb97e5d81918dba42d0dba; tests/evaluate_summary_quality.py 43adba53938c40f0dd74d31a2d757eae39d233ce; tests/test_english_summary_count_contrast.py 8f0e557d3b0320275860916b231aed23d6285fca; tests/test_english_summary_estimate_context.py 11c0b9350ae2965b6929596b6e7c6633de04bb9d; tests/test_english_summary_blanket_consent.py b1a0ee231dbc796650990c129a6ffe1bc85388a6.

This output-only repair addresses one actual omission, not the remaining photograph-participation and donation omissions, or overall summary quality. Full-suite/native/platform verification on the new commit remains pending; direct Git transport is DNS-blocked and publication uses GitHub API. The actual failed two-case translation trial is not integrated. No release, no weakened acceptance gates. Broader bilingual ASR/speakers, provider access, long-recording/whole-machine resources and independent language approval remain open.
