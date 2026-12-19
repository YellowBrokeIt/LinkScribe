# Source-scoped color lexical recovery — 2026-12-04

Parent b9e31197cd60f128281b22edfff46dac77ed3610; draft PR #2. The exact candidate archive from workflow 47301286167, artifact 15824561446, was recovered and verified: outer SHA-256 dc04222e49671e714935518259ac1782a46fcfc5225b8afd85088ffc3b52e58d, inner SHA-256 91f5341e7a4244eee87422282625f0de5cc9a4bcf967796890a6ae31d6ffa0d4, manifest names exact parent. Direct Git access failed DNS resolution.

## Actual failure and candidate

The exact parent translation artifact 15825583959 (workflow 47301286059) has ZIP SHA-256 e97cbe6acc154df4ff0a9ccc55cdd3a757021d8a6c62ff5b4e73f386eeac8d35 and extracted translation-evaluation.json SHA-256 374ac0685b83378b9eb4e0fc656b42954ecfff8ecdfd69afbdd6fb06b60ee5b2. All 12 cases completed: 6 automatic passes, 4 reviews, 2 errors. Both errors were explicit color substitutions. The short case originally changed blue cable to green and its isolated retry additionally changed red folder to green; the long English archive's raw paragraph retry again changed yellow box to red. The long translations have other major semantic errors too. Generic instructions to preserve exact colors did not resolve these failures.

The candidate supplies concrete bilingual lexical anchors derived only from the conservative source color/object matcher, on the already existing recovery request after a detected conflict. Examples are singular nominative with instructions to inflect appropriately. At most six unique pairs; ambiguous/coordinated or globally conflicting color associations are not supplied. No raw source prose is injected into the system message. No output substitutions, extra inference, new model, schema, user input budget, numeric/script/color validation change or acceptance threshold change. The normal first request is unchanged.

## Verification

Focused new tests: parent 0/5, candidate 5/5 (new request contract, bounded scope, ambiguity, both directions, retained bad output rejected, synthetic correction and neighboring entry preservation). Combined selected translation/summary suite: 756 passed in 2.66 seconds; not a full native/application suite. Both actual failed cases replayed through the real transport builder with the recorded default qwen3:4b four-thread requests/responses and cleanup events. Parent 11/11 exact request matches. Candidate 9/11 exact, only two retry system messages changed (+232 and +188 UTF-8 bytes); every other request field including user message, timeout, model, options and schema identical. Both old actual replies still rejected, as required. This is counterfactual replay, not new inference. Synthetic corrected short reply passes the existing checks; no semantic approval claimed.

Tested Git blobs:
- enhancements.py: 631c0eabcbe8fa13a9ee333b77f1ae26d68c327d
- tests/test_color_retry_lexicon.py: 973ba262a9c676987c12338dc7b7bc5cdbe352f2

At inspection, exact-parent platform, browser and candidate installation workflows 47301286117, 47301286090 and 47301286167 succeeded; independent QA 47301286059 still running after translation artifact upload. No manual hosted dispatch. New prompt efficacy, long summaries, faithful translation, provider acquisition, broader acoustic accuracy and whole-machine resource fit remain open. The prompt adds a small input overhead and may not improve actual model behavior; the glossary is deliberately narrow and may not cover other forms. Version remains 0.3.0; no gate closed or weakened.
