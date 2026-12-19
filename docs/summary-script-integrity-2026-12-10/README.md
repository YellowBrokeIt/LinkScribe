# Summary script integrity — 10 December 2026

Exact parent: `3258f905c521100e3e5bf3124b0795c92a847aee`. Version 0.3.0; no gate changed or closed.

## Actual evaluation

[Independent QA run 48615537474](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48615537474) passed both API suites, fresh Linux installation, actual upload and translation execution, but failed real summary. Parent platform, browser and source-archive workflows succeeded. Summary was 3/6 structural: all Greek cases failed. Long Greek ran 918.287 seconds with 19 inference requests and failed bounded reduction; the direct Greek responses were oversized. English long synthesis passed structural checks despite omitting the volunteer count contrast again. The prior supplemental excerpt did not fit this run's 3126-byte final input.

The actual second English map response included two grammar-saturated 138-character facts: one ended in "borrowed games must be rep."; the other ended in "Erin requires approval for额外p." The latter introduces Han characters not present in the input. The mixed-script corrupted note reached synthesis unmodified; the former structural evaluator accepted the chain. This is not a genuine semantic pass.

Summary artifact 16441825408, ZIP SHA256 `f2b76c11e520c4440060a85c92aeda072a4673b58d654f61d62db7e9dd4efe7b`, evaluation SHA256 `5b4a3dc3eafb5cf9c36c7901720875c0647ab20e7a46b71227ac31036dfdea8f`. Candidate source artifact 16439100834, inner archive SHA256 `57b1b54cc0cd55d914ecfb60bafd9a01bd8c7fbf62c703b9ac1e458f2fd9292e`. Manifest exact parent and all seven recorded source hashes verified.

## Implementation and verification

For known English/Greek summaries, check the decoded generated notes, indexed sentences, titles, summary and key points against the actual input of each inference. Reuse the existing translation Unicode word-run rules: Latin and Greek may coexist; another script is admitted only if its complete normalized run is already present in the request. Legitimate source-bound foreign names and mathematical symbols remain allowed. No changes to the model, schema, prompt, source input, retry budget or public output shape. Unknown or other source languages retain their existing contract. Independent evaluator checks actual completed response fields before phase accounting.

Exact parent replay of all 12 captured transport events (requests, timeouts, responses) reproduced the saved long English summary and the old evaluator accepted the chain. Candidate replay matched the first two inference requests and the cleanup/unload event, all three exactly, and rejected the corrupted note before any further inference. Original segments unchanged; independent candidate evaluator rejected the original full capture. This is replay, not fresh inference. No attempt to silently delete or rewrite the corrupted fact. The prior accepted result is now explicitly rejected if repeated; the transcript is retained by the existing enhancement failure path, which was not exercised end-to-end locally.

18 focused tests and 698 selected summary/Greek/script tests passed locally (PYTHONPATH=.:tests). Test cases include actual corrupted fact, every generated field, source-local preserved names, changed mixed-script words, compatibility normalization, notation, direct English/Greek admission and unaffected Japanese route. The three code blobs match the locally tested files.

## Limitations and next work

This prevents corruption entering later stages but does not make the model generate a correct replacement. The other clipped English fact (rep.) remains unresolved; Latin/Greek-only hallucinations, omissions, tense and semantic errors are not covered. The new source-local check can reject a legitimate different-script paraphrase or spelling not present in the request; this is intentional conservative admission, not a general language classifier. Fresh native inference and complete application verification are still needed. Long Greek summary, wider provider access, ASR accuracy and whole-machine resource verification remain open. No v1.0 gate weakened or closed.
