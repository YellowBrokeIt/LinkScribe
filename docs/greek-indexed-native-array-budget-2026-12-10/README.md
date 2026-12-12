# Native indexed Greek direct summary array budget — 10 December 2026

Exact parent: `fa9552664b4c366373cab21b86da6e02c2e82416`. Version 0.3.0, draft PR #2. No release gate weakened or closed.

## Actual exact-parent evidence

[Live-source QA 48479232542](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48479232542), job 148922349473: full Dailymotion recognition passed. Downloaded artifact 16368708729 matches the upload log SHA256 `97c32d16a1fa1bf75e493ba2a65380b88837f908366f3dd6aa4001ffd796efc0`. The report explicitly passes the actual mixed Dailymotion/YouTube batch (one success, one sign-in error), independent silence and white noise controls, and fresh server restart with two verified records plus identical batch history/exports. Standalone and batch decode each cover 734.1453125 seconds. Batch has 68 saved segments. Frozen restored-policy tail checker passed for the standalone case. Neither word accuracy nor provider gate is approved; the whole workflow fails and five individual YouTube/Vimeo acquisitions remain failures. No bypass attempted.

[Independent QA 48479232570](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48479232570): both Python suites, fresh Linux installation, real PyAV/Whisper/SQLite upload and translation job passed; actual summary job 148923020677 failed. Three English structural passes and zero Greek passes. Downloaded summary artifact 16371586224 SHA256 `4f21d4f8080f2801f773de02b95aa69fb2ba67843052c34c3cddf2c1f9996bff`, summary-evaluation.json SHA256 `88dffc05e7119381fea134f247c3e35bb4976dec9ea8580003ab229f60d544a9`. Actual direct workshop produced 12 sentences (872 characters, entire source, 864 tokens, 198.33s); quotation case produced 11 sentences (864 characters vs 859-character source, 833 tokens, 184.8s). Both correctly rejected. The long Greek case remained a bounded synthesis failure (923.299s). English structural passes include semantic omissions (e.g. the consent case checks permission, not each actual quotation).

[Platform](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48479232591), [browser](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48479232588), and [archive](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48479232600) workflows succeeded. Source artifact 16369590983 contains a source archive whose SHA256 `3c75c8beeda6a7893c408e57c60bc34cef577714cb959c1818be75969b1400d0` matches the exact-parent manifest.

## Candidate implementation

The actual direct model treated the previous twelve-item schema as a near-copy opportunity despite explicit length guidance. This candidate constrains native array cardinality using the existing 60% character target (ceil of target/85, bounded to 4–8), with matching reference bounds. Both actual direct inputs now receive a maximum of seven sentences. Larger direct inputs retain the ability to return eight points. No fixed per-sentence character cap was tightened: earlier native hard character caps clipped prose. Whole source, source-language grounding, 75% aggregate admission, chapter and output shape, model, 1024 generated-token budget, 240-second request timeout, unload policy, provider restrictions and all quality criteria are retained. The local validator rejects a schema-ignoring response that exceeds the sentence count even when its aggregate length fits; it never drops sentences or remaps indices to make the answer pass. Independent evaluation reconstructs the exact source-dependent schema and rejects out-of-bound saved projections. This is a generation constraint, not proof of meaning or improved latency.

## Local verification

- Exact parent: both new over-count controls fail because the old implementation accepted the synthetic eight-item responses under the aggregate limit; eight boundary checks additionally lack the new function. Candidate: all ten pass.
- Focused direct suite: 57 passed; combined summary/window experiment suite: 406 passed; selected translation and summary suites: 1364 passed.
- Replayed both actual captured direct responses through the candidate transport boundary. Source message, model, options, timeout and unload behavior match; only system instruction and response schema changed. Both captured outputs remain rejected (full copy / aggregate oversize). No fresh native inference and no successful translation/summary quality claim.
- Exact local tested blob IDs: 
  - `enhancements.py`: `aeae4b40d6195d5a084386381952a2a1ee561dc6`
  - `tests/evaluate_summary_quality.py`: `9b5c3495127272bc3ec643a31e4e3e8c86bbbddb`
  - `tests/test_greek_direct_summary_prompt.py`: `26ccdcfebe985c2f914a01da89c773d758734e3b`
  - `tests/test_greek_direct_indexed.py`: `b89b85d91c92fd3932e7be4f39077d22abbb8970`
  - `tests/test_summary_direct_copy.py`: `e7e9956c7675ba213853baadd4fbb2cd5960eca6`

The native grammar may still encourage selection of too few facts or produce incomplete prose; a new actual model run and independent meaning review are necessary. Long Greek synthesis still needs a distinct solution. Native ASR and local Ollama dependencies are unavailable in this container; do not treat synthetic replies as native tests. Existing hosted checks remain in place; no additional redundant manual runs dispatched.
