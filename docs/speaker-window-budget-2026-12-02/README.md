# Speaker-window budget before allocation — 2 December 2026

Exact parent `9c9731cb63c10e248b20814f4702ef13b1d5203d`, draft PR #2. The parent platform [workflow 46951442418](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46951442418) completed successfully.

## Defect and change

The window builder allocated the entire regular start list and all windows in a speech region before checking the cumulative cap. A synthetic maximum-length two-hour speech region at the supported 0.25-second hop incurred unnecessary allocations even though the unchanged 8,000-window cap required rejection. Boolean coordinates were also accepted as integer sample positions.

The candidate computes the exact regular and optional tail counts before materialization, checks remaining capacity, and uses a lazy range. Admitted geometry, near-duplicate tail policy, short-region handling, caps, inference settings and error text remain unchanged. Boolean sample positions are rejected. No model or quality threshold is changed.

## Local verification

Direct Git checkout failed DNS. The local harness executed the exact configuration and window function fetched at the immutable parent, then the candidate with the same regression file. Parent: 5 failed, 1 passed; candidate: 6 passed, including 1,000 seeded randomized geometry and exact-budget comparisons. Tests assert rejected regions do not enumerate windows, cumulative capacity, optional tail accounting, and rejection of boolean coordinates.

One local Python tracemalloc benchmark with a synthetic 7,200-second region and 0.25-second hop: parent peak 7,612,056 bytes and 0.1366 s; candidate peak 800 bytes and 0.000027 s. Both rejected the same plan. This measures only window planning for a rejected region, not decoded audio, inference, or whole-machine resource usage. No audio or model execution was performed.

SHA-256 of exact tested parent function: 46a3215b25427129cc90020e66f7fb4dcd6b75a037e113eca19051a4566239be; candidate: 569f9507ba7405b25654428c7dfaf7a63101ae3fccd27a629395509fb3430949; regression file: 567d094193e00706b0dc2587ba275909121b08082218cb31c8c03519460a4d36. FNV-1a fingerprints: fce8b5d7, bf2a3e56, f39bebd7 respectively.

Full app, new exact-head hosted tests and fresh acoustic inference remain outstanding. Language semantic quality, live providers and measured whole-machine resource gates remain open. No acceptance gate weakened.
