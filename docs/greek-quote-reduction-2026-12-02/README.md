# Actual speaker pipeline result and Greek quotation-context reduction — 2 December 2026 UTC

## Reviewed parent: `226d40d23d455d8866da62a62e3e81813180324a`

The [actual speaker pipeline](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46974794737) passed the previously fixed source-bound controlled English two-reader fixture. Downloaded artifact [15656172264](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46974794737/artifacts/15656172264) was checked locally (ZIP SHA-256 `1c09da7beb551351914003f8b43c52f07226eb1b5b19e5849967c1e79a554c93`). All 21 plan source bindings match the independently recovered exact parent source ZIP. The fixture hash, recorded model/phase contracts, acoustic scorer, all 202 resource samples, five exported file hashes and byte equality before/after job eviction, inner ZIP members, and SQLite integrity were rechecked locally.

| Criterion | Actual observed | Required |
| --- | --- | --- |
| Controlled speaker count | 2 | 2 |
| Assigned core coverage (221 of 258 sample points) | 85.66% | >=80% |
| Permutation-matched purity among assigned core points | 100% | >=95% |
| Sampled owned group peak RSS | 1,130,930,176 bytes (1.053 GiB) | <=6 GiB |
| Worker-reported peak process RSS | 1,195,696,128 bytes (1.114 GiB) | <=6 GiB |
| Worker elapsed including controller | 22.404 s | <=600 s |
| CPU affinity | 4 logical CPUs | <=4 |

Actual models were pinned faster-whisper Small and SpeechBrain ECAPA / Silero on CPU. The 34.635-second original fixture preserved the baseline recognized text, saved 16 segments (eight explicitly unassigned), and supported separate-process SQLite reload and five durable downloads. Acoustic coverage/purity scores apply to the controlled acoustic turns, not per-word or transcript speaker accuracy. No general speech accuracy, natural meeting, Greek, overlap, long-recording or whole-machine resource approval; the process group samples are not a system-wide measurement. Raw execution JSON SHA-256 `f65baad97f9833794fcdb59f0093c760ea22005042fe077c4926f797da2772cb`; app report SHA-256 `38764472abd1a0059d8dfde79fdb8fe863a65def6031dc0d193046617984e080`. The current-head plan and its November predecessors remain unchanged historical evidence.

Parent [platform](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46974794377), [browser](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46974794446), [candidate artifact](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46974794632) and actual file upload/fresh install jobs passed; [independent QA](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46974794687) failed both language jobs. Both complete artifacts were retrieved and hashed. The [translation artifact 15657269003](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46974794687/artifacts/15657269003) (ZIP SHA-256 `e7c00069426002a87beffd9698d81a4e729f35835e3258fb3cd64ec70ac8ffe7`) contains 7 automatic passes, 4 reviews, 1 error (financial amount marker recovery); this is not semantic approval. The [summary artifact 15658555905](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46974794687/artifacts/15658555905) (ZIP SHA-256 `52cd857f59335522a618444f752a994b3a1219c57352a8d504fa541e7eb64bf8`; report SHA-256 `781d87ec76b5d58f72d1cbf9fe070bc681c5319f769b1222bac8b657b1d00bd1`) records 4/6 structural passes. A short Greek direct request timed out at the unchanged 240-second deadline. In the long Greek case, the recovered 1,599-byte original quotation context was initially retained successfully, but the first reduction mixed it into 3,126 bytes of notes and returned valid JSON with exactly 220 characters, ending in an unfinished conjunction. The existing guard rejected it. The direct timeout and financial translation failure remain unresolved.

## Implemented correction

Treat only the already-eligible original groups recovered from truncated compact quote-bearing maps as preserved context. Do not send these groups through the note compressor again. Reduce the ordinary notes on either side independently, retain their order, and include each complete recovered original context in the final synthesis request. Do not use any incomplete model output or omit a note to fit. The unchanged 3,200-byte cap and no-progress/12-round limit still fail explicitly if the final synthesis cannot fit. There is no new retry, no change to generated-note limits, provider permissions, model, decoding, source corpus or acceptance thresholds. The independent evidence checker derives the preserved groups from raw request/response and source observations and verifies their exact final placement and the input to each reduction. It rejects dropped, shortened or changed context and injected incomplete model output.

## Local verification

Direct Git checkout is blocked by DNS. Downloaded the exact candidate archive [15655917427](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46974794632/artifacts/15655917427), outer SHA-256 `60f5bcf6559fa2775a9a96e1a73b57c302cac44c6836eb89ea839795c65ec699`, inner SHA-256 `d418e925d88cc9a1b71ba2236c119c32fe8a0cb8280d73d01f6792218e651b08`, manifest at exact parent. The three edited parent blob IDs matched GitHub. All three candidate blob IDs below were produced by local tests and checked on publication.

- Final focused test file: parent 7 pass / 3 fail; candidate 10/10 pass. One parent failure is the expected missing new helper; two exercise runtime behavior. The exact observed reduction text is in the regression. Negative controls include no-fit rejection and tampered quote replacement.
- 219 summary/robustness tests; broader selected summary/translation/robustness run 704/704. Full local collection blocked by missing yt_dlp; no full local integration claim.
- Exact offline transport replay (qwen3:4b, four threads): all 13 real parent inference requests matched byte-for-byte as Python request objects through the actual reduction failure. Candidate reproduced all 12 actual map inference requests exactly, then used **three synthetic** responses for two new reductions (1,147 and 1,523 UTF-8 bytes) and synthesis (2,622 bytes). All 11 original chapter starts, input immutability and independent source/synthesis accounting passed. No fresh model call, semantic improvement or resource benchmark is claimed.

| Tested file | Git blob |
| --- | --- |
| enhancements.py | b84e7d5fcef5a4f497026d1ef14ec6be9ecf13ea |
| tests/evaluate_summary_quality.py | 96c68b53bf0db7988b34f7b5c4b9127e13c16bb2 |
| tests/test_greek_summary_quote_truncation.py | 6c9633ab5bf9d019b73367e52b86799de11471d5 |

Exact-candidate hosted structural and actual model results remain outstanding. The earlier real acoustic result is scoped to the parent and is not a pass of new source; the candidate only changes summary note routing. Further work: native Greek direct request timeout and financial recovery, fresh bilingual semantic evaluation, broader acoustic/long-source/resource verification and provider restrictions. Version remains 0.3.0, draft PR #2. No release gate has been weakened or closed broadly.
