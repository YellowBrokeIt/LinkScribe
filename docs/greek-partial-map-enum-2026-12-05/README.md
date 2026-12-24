# Partial exact-source map enum admission — 2026-12-05

Parent: 39a1a05df6fa986c2a415ea93d1abdc264d167cc (draft PR #2). Release gates and version remain unchanged.

## Actual parent evidence

Exact parent independent QA [47472803485](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47472803485) passed both API matrices, fresh Linux installation, actual uploaded Whisper recognition/export, and real Ollama execution. Separate platform, browser and archive workflows also passed. All six summary cases achieved structural passes (long Greek 1156.063s, final synthesis 225.697s); translation 12/12 completed, 8 automatic pass and 4 review, no errors. Structural success is not semantic approval. Long Greek output omits the 96 received/24 duplicate/72 distinct count relationships, permission constraints and confirmed-versus-interested volunteers; it mentions the €215 cap but omits the unaccepted estimate and absence of payment. Long English also omits material facts. The previous source-bound reduction fix allowed the Greek execution to finish but did not solve coverage.

Summary artifact 15914341418 ZIP SHA256 24af6111b80b22c93029357bffb8b60e3cba639f0a66f163efcb59520eab31b9; summary-evaluation.json SHA256 924dcd6c1a817c3cb35d14e79f510cf8f3d2a644032dc5a807b374c11201258a. Translation artifact 15913053848 ZIP SHA256 502ddc299c869ac04445d4001e1548a73029edb49c501e695cfa02780927d2c4; translation-evaluation.json SHA256 664f637426a46aba67aa11fa09631c14089a614720b121b149fbd269090af73a. Source archive artifact 15912212624 manifest matches exact commit; inner ZIP SHA256 c1ea3989cdf5b739e23fe9137301cb3e73524aaaa77aa257987a4d8e0c005a98.

## Root cause and implementation

The exact-source compact Greek map grammar offered all singles but discarded ALL adjacent sentence pairs whenever the combined enum exceeded its budget. Actual archive map 0 supplied nine choices (1850 bytes); map 3 supplied ten (1908 bytes). The candidate retains every former choice and admits additional complete adjacent pairs individually in source order while they fit. In those two actual maps this adds three pairs each: 9→12 (2929 bytes) and 10→13 (2946 bytes). The new options include 24 duplicate copies/72 distinct photographs with the explicit clarification that the count is of images, not people or games, and the €215 approved cap/€128.40 unaccepted estimate and estimate/no payment statements. Existing quotes, split-segment exclusions, attribution, 220-character per-choice limit, 24-choice and 3200-byte enum limits, request input, generation budget, deadlines and retry count are unchanged. Independent evaluator reconstructs the exact expanded enum and continues to reject unauthorized mutations.

## Local verification

Parent new controls 0/3 passed; candidate 3/3. Targeted extractive controls 20/20 passed. Selected suite 981 passed in 4.35s:
    python -m pytest -q tests/test_*translation*.py tests/test_*summary*.py tests/test_greek_compact_synthesis.py tests/test_spent_retry*.py tests/test_isolated_*.py tests/test_greek_reduction_source_recovery.py tests/test_greek_partial_map_enum.py --disable-warnings

Offline replay of retained actual six-case transport: exact parent 43/43 requests, six saved results reproduced, independent source/synthesis observer passed. Candidate 41/43 exact; two changed requests only append three enum options apiece, with identical messages and limits. Retained actual replies remain admissible, same six outputs reproduced, observer passed. A separate synthetic reply selecting a newly offered financial pair exercised the source/synthesis observer; removing the option from the observed schema is rejected. This is not fresh model inference or proof the model will select the newly available evidence.

Tested blobs: enhancements.py 182462d7b268ef2b0698e17fc6b1a87322757337; tests/evaluate_summary_quality.py b14d814d4034b76a567e634b32233610b84cfe0e; tests/test_greek_partial_map_enum.py 2de0fc2ce55c6de67eec9234a475be4cf9c96c1a. Gate blob unchanged b32d941725ec527e030baf0276b585168cb8ce22. No new manual hosted dispatch.

## Limitations and continuation

This change fixes a deterministic omission of available exact evidence, not the model's selection preferences. Longer enums may increase grammar processing time; the existing upper bound remains. Source-order greedy packing is conservative, not semantic ranking; not all pairs fit and no cross-speaker or partial sentence is invented. Actual model compliance, semantic adequacy, consent/role accuracy, wider provider/acoustic/resource gates remain open. No v1.0 claim.
