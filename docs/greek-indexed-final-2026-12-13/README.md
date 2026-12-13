# Indexed compact Greek final synthesis trial — 13 December 2026

Exact development parent e54dc35fe7a4626558e30891fb515e7051b3df2d, draft PR #2. Stable master 71812b370eeb49774a465331290442a817eeb49a. Version 0.3.0.

## Actual failure and source recovery

[Independent QA 49070927884](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49070927884), [long Greek job 150944504530](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49070927884/job/150944504530), completed with structural failure for the long Greek case in 1107.785 seconds. The actual final synthesis request timed out at 240.102 seconds; Ollama logged 781 generated tokens at 3.89 tokens/s shortly before HTTP500/cancellation. The final unload succeeded. The saved transcript, source exports, database and fresh interpreter checks passed; generated summary/points/chapters missing, warning preserved. This is not a memory-exhaustion diagnosis. Earlier notes already omit important source qualifications.

Retrieved original artifact 16658668166, ZIP SHA256 a5cf6bc69f1d020b5ebc56b4840d36d84b2e5d2b0d3910c375a5c9fbb9817d6a (matches upload log), summary-evaluation.json SHA256 42cb0599c7de29b02052e0f123a0f0f9410ff082a6951f37f1359457c2fbae29. Exact source from candidate artifact 16658565160, outer SHA256 32bb4bf77e94c2ba378de298578d59a91bf3ab27f0f52abbe4905b05d667a8ac, inner SHA256 c31d594b33a412a82069ba07ebea9ec59379b842022e94da184e2f96676c5f9a; inner manifest commit and all seven reported source fingerprints verified.

Exact-parent fresh Linux install, both independent Python API jobs, real upload/PyAV/Whisper/SQLite/export, shorter summary job and translation job completed successfully. Browser 49070928033, candidate archive installation 49070928034 and platform 49070928032 succeeded. Combined summary corpus job failed. Successful structural jobs are not semantic approvals.

## Candidate

Isolated and default-off: LINKSCRIBE_EXPERIMENT_GREEK_INDEXED_SYNTHESIS=1 enables only the compact Greek final request. Generate unique factual sentences once; use ordered integer references for the summary and key points instead of repeating prose. Reuse existing indexed-direct and compact final validators; reject noninteger, duplicate, dangling or unused references, duplicate/incomplete/cap-saturated facts, and oversized projected summary. Keep original grounding, all note text, chapter generation and source appendix behavior, model, input budget, thread/context/token settings, 240-second request deadline, model unloading and the existing public result format. No extra inference or fallback. This is a new task shape, not a proven latency or quality improvement. The trial permits twelve distinct facts and preserves the existing eight-point and final prose limits; it may still generate too many tokens, reject valid longer facts, or omit essential meaning. Native response behavior and independent evaluator support remain open.

## Verification

- Local selected summary/Greek suites: 802 passed, 12 subtests passed (6.16s). 17 new focused tests; combined with existing compact synthesis controls 34 passed.
- Replayed the complete actual request sequence with default trial unset: 32/32 exact requests including unloads; original 240-second timeout reproduced without invoking native inference.
- Enabled trial: 31/32 exact requests (all prefix requests and final unload); only final system/schema changed, same 3140-byte input, options, timeout and model. Explicitly synthetic final response projected to the public result with 11 original chapter headings, intact input and closing source appendix. No fresh native inference or independent structural/semantic approval. The synthetic response is not evidence of coverage.
- Tested Git blobs enhancements.py b0d5a2c45214782ab0d669171f5edfd625b9b88f and tests/test_greek_indexed_final.py 8704bfd0ec3d28113badf821f12f14288fd05bce. Direct Git DNS unavailable; source via authenticated repository and artifact readback.

Commands: PYTHONPATH=.:tests python -m pytest -q tests/test_greek_indexed_final.py tests/test_greek_compact_synthesis.py ; PYTHONPATH=.:tests python -m pytest -q tests/test_*summary*.py tests/test_greek*.py tests/test_english_summary*.py

Next: run only changed tail against pinned actual local model using exact retained prefix; extend independent structural observer for trial before any integration, compare complete source facts and runtime. Do not retry the same timed-out task indefinitely. No release gate closed or weakened.
