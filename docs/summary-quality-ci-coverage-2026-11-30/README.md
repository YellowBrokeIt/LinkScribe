# Frozen summary-corpus execution added to exact-model QA — 30 November 2026

Parent: `e879914f6e2dea539f8f5646e569ccf0ae4180a5` on `feature/linkscribe-v03-reliability`, draft PR #2. Version remains 0.3.0.

## Exact-head failure reviewed

The exact-head independent QA run [46354731328](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46354731328) completed its structural, installation and actual audio-upload jobs successfully. Its real Qwen 3 4B evaluation completed all twelve translation cases but exited nonzero:

- 5 automatic passes
- 4 review flags
- 3 errors
- semantic quality: **unreviewed**

The actual run artifact is [15348537758](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46354731328/artifacts/15348537758). Review confirmed that sentence-aware fragmentation allowed the long English-to-Greek case to complete, but its output still contains material word and role errors. The long Greek-to-English case remains rejected by the numeric-preservation guard. Other automatic passes are not semantic approval.

## Verification gap found

The repository already contains `tests/evaluate_summary_quality.py` and the frozen bilingual `tests/fixtures/summary_quality_cases.json` corpus. The corpus contains six owned cases: four short English/Greek cases and two long-form cases (20 segments each).

However, `.github/workflows/independent-qa.yml` ran only the bilingual smoke and twelve-case translation evaluator. The summary smoke exercises two short owned examples; it does not exercise the frozen six-case summary corpus or retain those long-form outputs.

## Change made

The same isolated Ollama job now invokes the frozen summary evaluator after translation evaluation, writing:

`summary-evaluation.json`

The command runs without a case filter, so it requests the full frozen corpus. It uses the same pinned Ollama runtime/model already downloaded in that job; no second model download or service is introduced. Its exit status contributes to the existing nonzero QA result, and the existing JSON artifact wildcard retains its report alongside translation and smoke evidence.

A no-network workflow-contract regression ensures the summary evaluator remains in the real-model QA job, runs after translation evaluation, requests the full corpus, and is covered by artifact retention.

## Verification boundary

This checkpoint adds summary-model execution coverage; it does not approve any generated summary. The evaluator records actual prompts, parsed responses, source coverage, persistence, chapters and exports, but explicitly leaves factual meaning and fluency unreviewed for independent inspection.

No production summarizer code, model, decoding options, provider policy, transcript source, chunk budget, output schema, resource cap, corpus contents or acceptance threshold changed. The new exact-head hosted run and manual review of its six outputs are required. No v1.0 gate is closed by this workflow change.


## Workflow-contract test failure and correction — 30 November 2026

The first exact-head run [Independent QA 46356803819](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46356803819) failed in the new workflow-contract test. Both Python 3.11 and 3.13 logs show the same IndexError: the test searched for a literal backslash-plus-n sequence, while the YAML contains an actual line break. The Ubuntu run had 1,129 other tests and 54 subtests pass before this single test failure. Because the independent QA model job depends on the unit/API matrix, the real upload and Ollama jobs were correctly skipped. Fresh Linux installation and browser QA completed successfully. The summary corpus was therefore not executed in this attempt.

The test now splits on the stable real-ollama-integration: job key without encoding a newline in the delimiter. This corrects the test harness only; the workflow command, corpus, model, and acceptance criteria are unchanged. The next exact-head run must pass the matrix before its real Ollama job can execute the six summary cases.
