# Chapter navigation across long transcripts — 13 December 2026

Exact parent `1b6d569af64f646228130939ef512d31f1f8dd95`, draft PR #2. Source recovered from exact-head candidate artifact 16668837857. Outer SHA-256 ca64fccf84f9066407981393b2c5e57111fe6449fce2c465937c4bb477d70269; inner SHA-256 c1b784639f3e6a379da4ecb0e6cee14542219eb6feaa6e3748ccf4f4ac6ace41 matches manifest.

## Reproduction and correction

The production summary collected every unique source-map start but returned only chapters[:100]. With constructed 101, 125, and 201-map sources and simulated model replies, the last saved marker was always 990 seconds rather than 1000, 1240 or 2000 seconds respectively. All source text reached inference, but navigation silently lost the later portion. The other three parent test failures concern new helper interfaces, not additional reproduced defects.

Preserve the existing 100-marker storage contract. If more unique markers exist, select 100 genuine starts evenly across source-map order, including both endpoints, retaining the corresponding titles. This distributes by map index, not by elapsed time, and does not claim all map titles survive the cap. No extra inference, altered model inputs, invented timestamps or changed summary content. Show a neutral limit notice in the browser result and Markdown export whenever 100 markers are present, including legacy records. JSON shape remains unchanged.

The independent evaluator now derives the same bounded sequence using integer remainder accumulation instead of the production projection. For <=100 starts its exact existing check is unchanged. For >100 it now requires distributed coverage rather than accepting the earlier first-100 prefix; no corpus or semantic criteria are weakened.

Six focused local tests passed (1.50s); 744 tests and 12 subtests passed (13.26s) in selected summary, backup, export and speaker persistence suites. Actual application summary generation/chunking with simulated model responses covered 99, 100, 101, 125 and 201 maps; every map input was unchanged and the original source was preserved. Real SQLite, summary JSON/Markdown/ZIP and validated backup/restore passed. Browser code is not yet verified by real browser execution at this candidate. No fresh native inference, speech accuracy or whole-machine resource claims.

## Exact-parent actual hosted results

- [Independent QA 49097544095](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49097544095): API suites, fresh install and real upload passed; translation job succeeded structurally. Summary shards together passed 5/6 structurally, but the quotation/correction Greek case failed at 167.112s with an oversized direct summary. Its actual reply also contains a grammatically incorrect attribution of an undecided action. The long Greek case passed structurally after 1490.036s, but contains grammatical errors, omits the 24 duplicate-image count and relies on separate verbatim excerpts for closing decisions and volunteer qualification. No semantic approval. Artifacts 16669676664 and 16669889776 were downloaded and inspected; combined summary gate failed.
- [Live sources 49097544046](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49097544046): downloaded actual artifact 16668883740. Dailymotion single source, mixed batch, distinct restart and nonspeech checks passed; both YouTube fixtures and Vimeo fixture failed with explicit sign-in restrictions. Late-dialogue checker failed only late_dialogue_world_changed; other controls passed. No provider bypass or change to speech decoder.
- [Candidate artifacts](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49097544036), [browser](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49097544091), [platform tests](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49097544045) succeeded at exact parent, not at this candidate.

No gate closed. Version remains 0.3.0. No manual redundant hosted runs dispatched. Continue independent integration and language/speech quality work; provider restrictions remain external blockers.
