# Windows UTF-8 regression and independent language-QA deadlines — 1 December 2026

Parent: `44c0eccf046a5dfcb0ab795db4f98d97f2a74b1f`. Draft PR #2. Version stays 0.3.0.

## Exact-parent failure and diagnosis

Both push and PR Windows jobs failed the same six tests in tests/test_greek_summary_extractive_recovery.py, while Ubuntu and macOS passed. [Push matrix](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46626735421/job/142570330807), [PR matrix](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46626743300/job/142570360964). Windows Python 3.11 cp1252 failed decoding byte 0x81 in the Greek UTF-8 JSON fixture before the tested production path ran (1357 passed, 6 failed, 6 skipped, 54 subtests on Windows). Explicit UTF-8 decoding fixes the fixture loader; no test cases removed or assertions weakened. The other exact-parent hosted browser, candidate source installation, Python 3.11/3.13, fresh Linux and actual speech upload jobs passed.

The [actual language job](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46626735418/job/142570962912) was cancelled by its 35-minute job deadline after translation and five full summary cases. Artifact 15479911208 outer SHA-256 c06bc7d4100d9c1a598455b2fe9c8ccec7fc5e78dd54854b9072172c20ea6a80 matches the upload log. Translation 7 automatic passes, 2 review flags, 3 errors (elapsed duration, distinct names, numeric values). All 12 ran; no semantic approval. Long English-to-Greek completed structurally. Summary 5 structural passes, one failed long Greek; final report is incomplete. Source and transcript exports were preserved. Actual Greek first map exhausted 384 tokens in 136.324 s. Then three consecutive successful constrained responses selected exact members of the 9-, 10- and 12-entry source enums (63.383, 68.683, 59.294 s; 145, 161, 206 generated tokens). The first two selected introductory content, so useful fact coverage is not established. The next request disconnected at job cancellation (37.866 s) and cleanup failed to connect. No evidence proves OOM or a model-specific crash. No complete long Greek synthesis or semantic approval. Translation corpus took 850.026 s; summary report took 1110.117 s before interruption.

Retained artifact extracted file SHA-256:
- integration.json: a81f4cf849c3815d5f46d645072d600971b75ed93c7fe2e0d8c0ef31412576b2
- translation-evaluation.json: d41151285a64aa4dad0fec5467519dbfd5c13435091b11b6028d7fad545d291f
- summary-evaluation.json: 47b63c680a78b6026413476723bcd9742606e50f6e7ba6629effa741c4c9eb04

## Execution correction

The existing independent QA now uses two required matrix jobs, translation (including the existing full bilingual smoke with summaries and exports) and summary (the entire six-case corpus). Both retain the 35-minute job timeout, identical pinned runtime and model, four threads, local-only environment, full corpus commands and nonzero exit propagation. Fail-fast is false; neither can cancel the other. The smoke executes once, each corpus executes once. Artifact names now include the suite suffix; the prior combined artifact remains unchanged. This separates runner deadlines rather than lengthening individual inference or relaxing actual product resource limits. A second runner repeats setup/model acquisition and may increase aggregate billed minutes; the two suites no longer consume each other's wall-clock deadline or repeatedly lose the end of the Greek evidence. Both required job results still contribute to the workflow conclusion; incomplete, cancelled and failed runs are not passes. Production source, model access, frozen data, validation thresholds and existing release gates are unchanged. This is diagnostic execution reliability, not a claim of faster or better summaries.

## Local verification

Exact candidate source recovered from artifact 15475331276 (outer SHA-256 8f55fe736308c2e05392487b6088b879cad9f4eb0f2569748586c018d82db252); inner source ZIP SHA-256 a14b2c1004acd844f3b6be6b39ae3b527aef16e8e7c2b52fbeff4add241cc9f8 matches manifest for exact parent. Under a simulated cp1252 default, the original implicit fixture read throws UnicodeDecodeError, while the corrected explicit UTF-8 reader loads all 20 Greek source segments. The actual workflow dispatch shell was executed with a controlled Python executable for both successful suites, both translation failure cases, summary failure and invalid suite. Failures still propagate and the translation corpus runs even when smoke fails. Full selected language, lifecycle and workflow-contract suite: **564 passed**. Focused combined: 32 passed. Six Bash execution controls run on POSIX only because the real workflow uses Bash on Ubuntu; the matrix/contract assertions and Greek fixture tests run on Windows. Local actual Ollama and full audio stack unavailable; no new model inference or full application test claimed.

Locally tested exact Git blobs:
- .github/workflows/independent-qa.yml: 012a4a5fb7081e7ca889981e701770587430713c
- tests/test_quality_workflow_contract.py: 8ab626a88ef13e84c309fd51b831cd1c847f9d1d
- tests/test_greek_summary_extractive_recovery.py: affcf6fca3a3a344e33e455ae95578b2df7dbb4d

No release gate closed. New hosted results, complete long Greek inference, semantic review, provider/speech/speaker quality and whole-machine resource verification remain necessary. No manual redundant hosted runs dispatched.
