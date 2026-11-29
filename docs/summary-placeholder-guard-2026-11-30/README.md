# Summary instruction-echo rejection — 30 November 2026

Parent: `07b7eddfc3e9d81e1573ee7118a91c2d2d354a66` (`07b7edd`), on `feature/linkscribe-v03-reliability`; draft PR #2. The current release-gates record and the latest source-path normalization evidence were read before this follow-up.

## Actual output that exposed the defect

The real Ollama 0.40.12 / `qwen3:4b` smoke artifact `15331401374` from [run 46313691720](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46313691720) contained this accepted summary value: `A concise factual summary of the transcript content in English, at most 8 key points`. It is a prompt instruction, not a factual summary. The Greek smoke summary also repeated partial points, but that broader quality issue cannot be solved with a safe deterministic string check.

## Production correction

`_summary_result` now rejects the exact known English/Greek instruction template after Unicode NFKC normalization and whitespace collapse, case-insensitively. It still accepts a factual summary that merely mentions the words `concise factual summary` inside a larger sentence. The original transcript, key points, chapters, model, prompt, response schema, context and quality thresholds are unchanged. The guard does not claim semantic validation or approve any model.

## Local verification

- The exact `_summary_result` function body and its new matcher were exercised in a standard-library-only isolated harness.
- **4 focused tests passed in 0.03 seconds**: the exact observed English echo, case/whitespace-normalized Greek-labelled echo, legitimate quoted use of the phrase, and an ordinary factual summary with chapter preservation.
- No model inference, full application import, hosted suite or fresh validation set was run. The new repository test imports the production `enhancements` module and will be included in the maintained test suite when that suite next runs.

## Scope and remaining quality blockers

This is a fail-closed guard for one observed placeholder, not a fix for the model's inaccurate Greek terminology, malformed amounts, long-form omissions, repetitive Greek points, speaker attribution or summary fidelity. The numeric preservation guard remains strict. The 12-case run still has 5 automatic passes, 4 review flags and 3 errors; semantic quality remains unapproved. No model or provider access restriction is bypassed. Version remains 0.3.0 and all v1.0 release gates remain open.
