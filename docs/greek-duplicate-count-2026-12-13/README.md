# Greek duplicate/distinct count downstream trial — 2026-12-13

Exact development parent: d85ad8447bf75e2f82bb5702fe2443f0a8459668; stable: 71812b370eeb49774a465331290442a817eeb49a. Draft PR #2. Source archive artifact 16644573105 outer SHA-256 3d3c908c3465dd3d72b42b4b3c5fc035236dcce7608cc267174de6c48fe043cf, inner SHA-256 43b82595d72a84007173ba1c1f307e24d7f5a8ebf9453cd9400987a88b27b47e, source manifest verified.

## Actual English trial result

[Run 49045143875](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49045143875), artifact 16647071509, SHA-256 3efb222037cbd9a56a70ad3f9f53b38845bb669ee1332b69965286d8aeb213b7. Exact runtime/model returned three complete note strings in 28.325 seconds (stop), lengths 124, 172, 176 characters. The last two exceed the original 138-character limit, so validation correctly rejected the result. Relaxing native grammar alone did not resolve overpacking. No promotion or rerun of the same experiment.

## Actual Greek failure and candidate

Long Greek native artifact 16644884576 outer SHA-256 639cd8b4a1cfa0e3b851da2af8e3b54e792aaabe1626be92a65f1b68a9ac5a85; ledger SHA-256 c1ad3cafe4af19485ec94bce677cca2d24644a5e6acf92842a9ffa7f22069115. Map event 0 stopped at length; successful compact map event 1 retained the opening 96 files but omitted the 24 duplicate and 72 distinct counts and preceding actor sentence, although the exact admitted enum included the complete pair. The final synthesis input already used 3182 of 3200 bytes.

The review-only, default-off ContextVar enables exact source-bound supplementation and protects that note against reduction. It requires a unique, complete, explicitly ordered Greek duplicate/distinct contrast with unambiguous binding in the existing enum; preserves preceding declarative context and speaker; does not replace partial overlaps or invent arithmetic. No token, byte, time, resource or acceptance cap changed. Independent QA reconstructs the extra choice and protected reduction separately with explicit opt-in. The initial default-on experiment failed 19 regressions; independent checker repair resolved three, but 16 historical reducer replay/fixture incompatibilities remained. Therefore the candidate is not enabled by default or promoted. The default exact original behavior remains required.

## Local verification

Selected translation, Marian and summary regression command: PYTHONPATH=.:tests pytest -q tests/test*summary*.py tests/test*translation*.py tests/test*marian*.py. Final result 1663 passed, 12 subtests passed (15.96 seconds), including 25 new focused controls. Workflow YAML parsed locally. Exact parent transport replay 33/33 events with original output; opt-in prefix 18/18 exact original events (12 map attempts and six unload acknowledgements), then an observed changed reduction request and protected source pair. Source unchanged. No fresh native inference in local tests. The scoped workflow replays maps then runs only changed downstream stages with pinned runtime/model identity and unchanged bounds. It is an experiment, not full fresh application verification. Final output meaning, broader coverage, performance and release eligibility remain unapproved. No gate weakened or closed.

Tested file blobs: enhancements.py fe524860e760df41022836e87fbaf5448daf5067; tests/evaluate_summary_quality.py 162adb2ab2d4f523f64c6766006644d229783288; tests/test_greek_summary_duplicate_count.py 1ad1c40788944076edbeaa0e39767bb293d10c75; probe.py 67ec81814d9fad47c845859387e5abfc10dfb074; workflow f358c471863347546edabe52aaab71e3ab98e043.

Version remains 0.3.0. No user Linux testing required.
