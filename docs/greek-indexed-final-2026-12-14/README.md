# Indexed Greek final synthesis — isolated development trial, 14 December 2026

Parent: 39c7cdd235b9e4c29abe8211c421bec5bc3cae11; draft PR #2. No production change, default switch or release-gate change.

Exact parent source was recovered from candidate artifact 16703066477; manifest and inner source SHA256 ed470029d24ade87eed739a9a080fecc68144c2aee57f48b245a268ce9ae79b5 verified. Direct git failed DNS. [Native QA](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49178517210) passed installation, both Python API suites and real upload. [Platform](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49178522558), [browser](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49178517190), [candidate archive](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49178517244) passed.

English long summary now passes structurally (252.631 s), unlike the preceding parent; meaning unapproved. Summary total 4/6 structural. Short Greek quotation exceeded its existing ceiling; long Greek failed after 1129.352 s at final synthesis (240.102 s timeout). Recovered artifact 16703784689, JSON SHA256 41012fae4ecb94fa8414c45a21a302bb0b659b165eb05d2572cec101d73d585d. The exact final user text is retained byte-for-byte, 3140 UTF-8 bytes. Translation 9 automatic passes, 2 reviews, 1 error; long English-to-Greek retry again mistranslated interview as letter. Its validator preserved the original. Translation report SHA256 860f25490241526c41751a545a9c793c1497d4888ffe538a912586630a58ef1f (artifact 16703597759).

Alternative: generate each factual sentence once; summary selects ordered distinct integer references into the same admitted sentences, all of which form key points. Preserve the existing compact point/summary ceilings, model digest, runtime, timeout, context and four threads; reduce generation allowance from 2048 to 1024 tokens. Exact captured final input, one inference and unload, no retranscription or repeated reductions. Reject invalid references, duplicate facts, cap saturation, placeholder, unexpected script and invalid aggregate output, without clipping. Reuse production projection and output validation. The captured notes already omit important source details (volunteer contrast, duplicate count, permission scope); even a successful trial cannot establish end-to-end semantic quality. This measures a different final generation contract on identical input, not a full app or whole-machine resource qualification.

Local actual source tests: 569 passed, 12 subtests, 5.64 s, including 23 focused controls. First run 22/23 exposed punctuation disguising a schema label; fixed before rerun. Inference responses are constructed, timeout is simulated, native Ollama not available locally. Native trial is scoped to the review branch to avoid automatically rerunning the complete costly matrix. Actual inference and review are pending; no claim of improved quality or speed yet. Version remains 0.3.0.

Tested Git blobs:
- tests/probe_greek_indexed_final.py: 561af619f67d4fb86f791dcb8a48872c0af5fdd3
- tests/test_greek_indexed_final.py: 79582a68725b86424dc84d1c06184fcbbb09dfef
- tests/fixtures/greek_final_timeout_2026_12_14.txt: e1b28f79165e3d57ffd8b524e83be5eba24b436a
- .github/workflows/greek-indexed-final.yml: 068d911a595f59311b7d1c9d88b6735d115a373a
