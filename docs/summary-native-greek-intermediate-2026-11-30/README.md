# Native Greek intermediate summary instructions — 30 November 2026

Parent: `746539675b86f692931549b8f6b64ee40c777737`; development branch feature/linkscribe-v03-reliability, draft PR #2. The release gates and most recent schema-echo evidence were read before work.

## Exact-parent verification and actual failure

All five workflows for the parent had completed. [PR matrix 46504888282](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46504888282), [push matrix 46504879514](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46504879514), [browser 46504879500](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46504879500), and [archive 46504879220](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46504879220) succeeded. [Independent QA 46504880514](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46504880514) passed both Python API jobs, real upload and fresh Linux installation; its actual Ollama job failed.

Downloaded artifact 15422711390 has SHA-256 `e35c5fdd95abf5f5c2b94d85c0a4c49247946ed28e95de16d037078ca8800305`, matching the GitHub digest. Translation completed 12/12 cases with seven automatic passes, one review flag and four errors. Summary completed evaluation of six cases, five structural passes and one failure; the owned bilingual execution smoke passed with meaning explicitly unreviewed. Long Greek photo-archive map 1 hit the 384-token cap; its single compact retry stopped after 233 tokens with valid JSON but exactly 220 characters of notes, ending mid-word in “αναφερότ”. The existing cutoff guard correctly rejected it; original transcript and exports persisted, no summary was saved. No quality gate is closed.

## Alternative implementation

Instead of reducing hard limits again or allowing more retries, the Greek intermediate map/reduce instructions are written in Greek, retaining grounding, roles, negation, permission actions, chronological order, correction precedence and schema-only output. They ask for one or two short complete sentences, approximately 22 words or 150 characters, and an explicit sentence-end stop. This is soft guidance, not a new output cap. The same instruction is used for the initial attempt and the existing compact retry. English, direct and final synthesis prompts remain unchanged. The model, source chunks, schemas, generation limits, retry budget, timeouts, evaluator, frozen corpora and acceptance criteria remain unchanged.

## Local verification

Exact parent source archive artifact 15420855200 outer SHA-256 `fed862219ef5b29d12cda387c4551c5a380218b0346e200ac429eef0a153d6d9`; inner archive SHA-256 `729b943a139e74eb6585d66f32db99b6695f7c93dd4335ecd4a93678b79773ea` matches manifest for exact parent. The original enhancements.py blob matches parent evidence. Initial targeted tests exposed English-only prompt assertions and a test double that inferred reduction from English prose; changed these to verify the equivalent Greek instructions and classify requests by the real schema. All existing source, budget, retry and transport assertions remain. Added a Greek locale/speaker/source contract test.

Local command: python -m pytest -q tests/test_translation*.py tests/test_marian_translation.py tests/test_model_lifecycle.py tests/test_ollama_configuration.py tests/test_ml_privacy.py tests/test_summary*.py tests/test_greek_summary_length_recovery.py tests/test_features.py tests/test_enhancement_robustness.py — **595 passed in 7.03 seconds**. The six changed Python Git blob hashes were independently matched against locally tested bytes before publication.

This is a tested request-construction experiment, not evidence that native prompting improves actual model output. Greek instructions may increase tokenizer cost, and the short sentence guidance may omit facts; new real-model inference and semantic review are needed. Do not waive any release gate. No v1.0 release.
