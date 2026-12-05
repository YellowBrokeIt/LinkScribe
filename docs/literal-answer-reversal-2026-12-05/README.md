# Literal answer reversal: 5 December 2026

## Actual alternative-model result

[Run 47542610958](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47542610958) at 4ff623baa8e82b11788421d6c9efdf7688fbc615 completed the previously timed-out long English-to-Greek case in 212.938 seconds with eight inference requests and four cleanup controls. The selected case passed automatic indicators but the corpus was incomplete and semantic quality unreviewed. Artifact 15941684201 was downloaded and its ZIP SHA-256 verified: 08532e7b43e284c7f8fb45d9ef1b740fdd0eb26d1d71e4aa688ad7ea063556b0. Extracted translation.json SHA-256: 9eeead256eb559629cf9240bfb9539f6946c17fbb45bb26378adb9a0902bd8e2.

The actual fifth paragraph reverses the explicitly quoted instruction to answer only yes into "απαντήστε μόνο «όχι»" and also substitutes the word no for yes in the explanation. Other errors include counted becoming searched, copied becoming cut, silence becoming peace, planned review actions becoming completed, and loss of the explicitness of Sofia's approval. No semantic approval or model promotion. The process measurement reported complete 642 samples, peak combined RSS 3905 MiB and PSS 3891.3 MiB, under the existing 6144 MiB process budget; not whole-machine fit. Do not treat faster completion as a quality pass.

## Candidate

Based on exact feature head f9ce5f1c510a6c78b59ce3aa94c3720d3d49c896, downloaded candidate archive 15938922725; verified inner SHA-256 3aad9fb51236cfafb946484cc53ac92df89f69063b7e822a7a8e1886593173eb and matched original production/evaluator Git blob identities. Reject clearly opposite, uniquely identified literal yes/no answers in corresponding recognized metalinguistic contexts at the shared final result boundary. Flag the same signal when independently reviewing retained outputs with the evaluator. Do not guess general negation, unrecognized grammar, omission, or ambiguous choices. No model requests, model settings, resource limits or acceptance gates changed.

## Local verification

* Full actual retained output accepted by parent final admission; rejected by candidate with explicit reversal warning. The evaluator flags the retained output. Exact source and returned fifth paragraphs match the regression fixture.
* All reference translations in the frozen 12-case corpus had zero literal-answer conflicts.
* 18 new focused tests, including actual observed paragraph, reverse direction, ambiguity, unknown language, preserved original data, and synthetic single-inference boundary failure; 1042 selected translation/summary/enhancement tests passed in 8.55 seconds.
* Tested Git blobs: enhancements.py fa8e6de21bc184402d9edca9f9413c2bb5535801; tests/evaluate_translation_quality.py 05c39df9df8e73916b0de09c11e57cbe43c4a3ee; tests/test_translation_literal_answers.py 6017c0872cd09dbb3bf91db80ed70c89df926a70.
* This is deterministic rejection, not a successful corrected translation or fresh inference. The evaluator uses the same conservative guard, not an independent semantic classifier. It can miss different phrasing, omissions, and other meaning errors; some complex contexts may be rejected. Full suite and new packaged installation not tested in this increment. Existing live-source and language gates remain open.

Keep on review branch to avoid repeated default-model workflows while consolidating existing review checkpoints. Next investigate a broader compliant translation strategy rather than promote Ministral on this result. Preserve the Greek cap recovery checkpoint and current default-model path. Release gate blob b32d941725ec527e030baf0276b585168cb8ce22 remains unchanged.
