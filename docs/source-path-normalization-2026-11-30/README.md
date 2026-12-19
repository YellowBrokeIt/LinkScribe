# Public source path identity — 30 November 2026

Parent: `369d8a2947123f1c0fb8dcebfb8d2824e5a05741` (`369d8a2`), on `feature/linkscribe-v03-reliability`; draft PR #2. The release gates and the latest numeric-preservation and numeric-separator records were read before this correction.

## Reproduced defect

`sources.py` used `url.path.strip("/")`. That removes every leading and trailing slash, not just the structural URL delimiter and one optional trailing slash. Nine malformed paths were therefore accepted as valid public IDs, including `youtu.be//<id>`, `youtube.com//watch`, repeated Vimeo path delimiters and Dailymotion double slashes. The parser silently canonicalized these malformed aliases.

## Correction

The parser now removes exactly one leading path delimiter and at most one optional trailing slash. A normal single trailing slash remains compatible; repeated leading, internal or trailing slashes are rejected by the existing provider path and ID checks. Allowed hosts, video-ID patterns, canonical routes, query stripping, privacy handling, provider policies and acquisition behavior are unchanged. No network request or provider restriction bypass is involved.

## Local reproduction and verification

- The exact pre-change `sources.py` reconstructed from the parent was verified against its Git blob `b33bfafb8783e2c0dd624c6a5416c1089f24ab20`.
- Before the correction, the new path regression set produced **9 failures and 5 passes**: all nine malformed repeated-slash forms were accepted; all five one-trailing-slash compatibility cases passed.
- After the correction, the existing 24 source-identity tests plus 14 new path tests passed: **38 passed in 0.05 seconds**.
- Python bytecode compilation succeeded.
- Corrected `sources.py` Git blob: `112cf74b379f51b4a0ff13dec1abab0a05c0e0ba`; SHA-256 `7982770450bd86d5c8314967a05d1b2dac8b4aad0b442943b4ce52585712d7d6`.
- New `tests/test_source_path_slashes.py` Git blob: `0771a197b1cc8801da580fdacc2b439fee809bd9`; SHA-256 `dcb3d93334fe1d7abc183a6b61d0c5b1e05d24011b25de2c33d11d8942b889c4`.
- Existing `tests/test_source_link_identity.py` was not modified; its parent blob `f23de1a9d15e94d6e9bc38416b34c19071352c87` was reproduced exactly in the local harness.

This is a local parser regression checkpoint. No full application import, live provider download, media inference or exact-new-commit hosted suite is claimed. The change is narrowly covered by the real production parser and deterministic no-network tests.

## Actual latest-head language QA failure reviewed

The parent commit's `Independent LinkScribe QA` run [46313691720](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46313691720) failed in its real Ollama job. The exact log and uploaded artifact `15331401374` were inspected. The artifact ZIP SHA-256 is `d5a84d95f1a74f1cd4b62a0b88704f6327bf52b387334799dca2d6f3ba01a066`.

Ollama `0.40.12` with `qwen3:4b` completed the 12-case translation evaluation with **5 automatic passes, 4 review flags and 3 errors**. The errors were the Bitcoin-amount case and both long-form English/Greek cases. The guard correctly rejected `5,000 sats` rendered as `5,00.000 sats`; the long outputs also contained corrupted terminology, changed facts and incomplete clauses. The separate smoke script reported execution `PASS`, but its `semantic_quality` was explicitly `unreviewed`; its English output rendered “transcript” as a different noun, and the summary copied the instruction phrase “A concise factual summary of the transcript content in English, at most 8 key points.” The Greek summary repeated partial points. None of these outputs is quality-approved.

The model, prompt, context, numeric guard and acceptance criteria were not relaxed or changed. This parser fix does not address the separate translation and summary quality blockers. The 369d8a2 parent also had successful standard tests, fresh Linux install, actual Tiny upload, candidate packaging and browser QA; the independent language QA failure remains visible.

## Remaining work

Continue with fail-closed summary placeholder handling and improve long-form translation behavior only through measured, independently reviewed changes. Preserve the numeric rejection and original transcript on failure. Fresh held-out bilingual validation, faithful summaries, broader acoustic/speaker accuracy, restricted-provider acquisition and whole-machine resource fit remain open. Version stays 0.3.0; no release approval is implied.
