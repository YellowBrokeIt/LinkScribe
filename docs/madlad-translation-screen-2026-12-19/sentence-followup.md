# MADLAD sentence-first follow-up — 2026-12-19

Isolated experiment, not a production model or release. Feature parent
2618fbf5042861f0e782369713be52586659f10c; experimental parent
81af1d101a5e47735be1359ee452415ac2a1fadc.

## Actual failed native screen

Run https://github.com/YellowBrokeIt/LinkScribe/actions/runs/50498759782
completed, native job 155817168137 failed. Downloaded artifact 17314685752,
ZIP SHA256 8c60f71fd3aef679539db2baf39f46b97d36c1368d3d19cc8bd6930729e5c9e2.
Translation JSON SHA256 a151bce97b7393bdf8afc7b67f7a531c1c0cfead75a55dbb20247d7a6e94de29,
matching resource report. Exact candidate archive 17311726056 recovered with
outer SHA256 03e05f1d4598dc60e6934a49252a0568b7c5b568466999a181a07f3bb7bc007c;
inner source ZIP SHA256 6509217199509088273d8b88448efc2c638851e07946894c6b068a8efd4fa9d9.
Production enhancements, evaluator and corpus hashes match native report.

Five cases completed: 2 automatic passes, 3 errors. Neither automatic
pass establishes semantic approval. The people case uses Nick/Helen in
one sentence and Nikos/Eleni in another, making identity inconsistent.
The Bitcoin case lost sats units and substituted items; the production
financial validator rejected it. A long Greek request omitted the first
sentence and reversed the direction of lending in a returned hypothesis.
Both long-form cases ultimately exhausted 512 decoder tokens without EOS:
177 input tokens -> repetitive Ni/kos (192 each), and 162 input tokens ->
384 occurrences of Sigma. These are native decoding failures, not network
or dependency failures. Peak process RSS 4094291968 bytes (3904.62 MiB);
337.131 seconds elapsed, model unchanged and unloaded, budget 6144 MiB.
Not a whole-machine measurement.

## Repair

Use existing language-aware Marian sentence boundary logic before the
existing MADLAD token limiter, with no truncation or modification of the
source. Reuse production reassembly/output cap and final validators;
preserve exact separators and segment metadata. Real captured failing
inputs now route into 8 and 5 sentence units, respectively (122 and 113
maximum source characters); lossless concatenation verified locally.
This is not native token or decoding evidence for the new inputs.
Existing 256 input token and 512 output token bounds, beam settings,
model hashes, corpus, acceptance and memory budget unchanged. One new
focused native screen is justified by these exact failures. No promotion
if it still changes names/roles, omits facts, changes financial units
or fails completeness. Sentence routing may lose context; inspect actual
hypotheses and semantic criteria, not merely automatic pass counts.

## Verification

Recovered exact feature source archive. Local 133 tests passed (10 new
sentence-routing/reassembly tests; existing Marian, EuroLLM, translation
evaluation and translation-model suites). Native inference simulated in
new controls; no fresh native result. Verified exact failing artifact
requests were losslessly partitioned. Existing experimental probe and
workflow are patched at known contexts; full new adapter controls and
fresh native execution are delegated to the isolated path-scoped workflow.
No production code, gate, version or stable branch change. Direct Git DNS
unavailable; publish via connector with expected-head, non-force update.
