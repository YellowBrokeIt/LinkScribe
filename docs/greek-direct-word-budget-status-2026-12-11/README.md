# Greek direct word-budget condensation and completed-status admission — 11 December 2026

Exact production parent 8fa7f8b226c9435005a6f1782bcbde80b0d7ec93; staged QA-only ancestor 342503a556e9c3abd796a299cdb7c10418b118dc is a direct child with exactly three resource instrumentation paths. Draft PR #2, version 0.3.0.

## Actual failure

[Independent QA 48705995892](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48705995892), job 149717937460, completed but failed both direct Greek cases. Downloaded actual artifact 16484715934 ZIP SHA256 e19b94026219ec282db976f69f617cb129f48c6f68a5f737678a71ea2b23600b, summary-evaluation.json SHA256 50afae3118d385ac5522b1f1a9fb297fb1305d849b87f56dd7bb536ef3ec3e3d. Workshop 808/654 characters at 202.545s, quotation 811/644 at 192.698s; original transcripts and exports preserved. Workshop duplicated the bicycle count, omitted the per-bicycle contrast and explicitly asserted a conditional future event as completed in its sixth sentence: "Οι προσφορές δεν έχουν επιβεβαιωθεί, οπότε η παράδοση των δύο ποδηλάτων αναβλήθηκε." Raw response content SHA256 9c7d7ebde7484b655c22b4af8908b5ca024027a24aba704289d66876f1aac97c; sixth sentence SHA256 230e508119be26b9a474b136d42d714d0d4ec9528d6eab45aea80011dba856b5. The full actual response was correctly rejected for length; the exact sixth sentence alone in a hypothetical shorter result was admitted by the parent. Quotation essentially paraphrased all four source segments. Long Greek structural pass (1/3 Greek overall) and 3/3 English structural passes are documented in the preceding resource evidence, not semantic approval.

## Candidate

Replace the per-maximum-sentence character average (which can invite filling every slot) with a source-derived whole-output soft word target (60% of whitespace-separated source words, 82 and 77 in these cases), explicitly requesting condensation without repeated facts. Keep full original source and speaker annotations, existing character targets/ceilings, native schema, model, 1024 generated tokens, 8192 context, 240-second request, unload and output checks. Actual prompt size 1785 -> 1777 UTF-8 bytes for both cases. This is a joint prompt-task adjustment, not a proven language-quality fix.

Extend the existing narrow conditional postponement guard to the identical fully qualified subject (at least three words) asserted as past, alone or as an explicit causal consequence after οπότε, when the source has an explicit conditional future and no explicit completed postponement. Leave shortened subjects, uncertainty markers, negation, questions, quotation and mixed source alone. Do not repair or silently replace text. Independent evaluator mirrors the admission rule without calling production. This remains a limited lexical rule; alternate paraphrases and ambiguous statements can evade it. The historic count-aware trial retains its original prompt builder rather than inheriting the new production prompt.

## Verification

Recovered exact source archive 16483837177, manifest commit verified, inner SHA256 37c34d184ea6327126c8c675215b8802709d755f12fec251d7f49878ad68601b. Parent enhancements.py SHA256 2177d1405663eb12a8379f0b4c352069342044341f3ccc20d6d28db79d2a9ab0 equals actual workflow fingerprint. Git clone DNS unavailable. Parent replay 4/4 exact events for both failed actual requests and unloads; candidate replay 4/4 except both system strings, actual bad replies still rejected, source unmodified. Hypothetical shortened actual sixth sentence parent admitted; candidate rejects, independently checked by evaluator. Initial prompt was 1845 bytes and failed existing budget tests, corrected to 1777; uncertainty regression exposed casefolded Greek final sigma and was corrected. Broad suite exposed stale direct-copy prompt assertion and historic probe dependency; preserve the old probe prompt and update only the wording assertion while retaining all output checks. Final 95 focused tests passed; combined selected summary/Greek/translation/Ollama regression command passed 1663 tests. No local Ollama/native inference. Candidate normal hosted verification required.

Previously staged cgroup sampler and focused tests integrated by ancestry without changing their blobs; read-back identities 44ed9ced4ce439ac5ccdca817eb71ca09c0a43d4 and 1ebc29e715f2abfff81cb0cf41c30148133872d6 match prior tested evidence. Do not claim full workload fit from instrumentation alone.

Tested production/test blobs:
- enhancements.py c8a893633cdf33973e47d57f6ce76c17dfa6b2e0
- tests/evaluate_summary_quality.py 9061bdf0dcdd811a064e66302a641d47c131eb91
- tests/test_greek_direct_summary_prompt.py 842d61ab594055fe8d9897e66aa35e682d5df9c9
- tests/test_greek_summary_conditional_status.py 34b64d81b7eaf16966ee1f934afa8f1e07b0c008
- tests/probe_greek_direct_budget.py 642b574194bfedef16fb972c80920b9097ac83b7
- tests/test_summary_direct_copy.py 90387ce0920824cde7241887ab5496d9c6ad42f4

No new release gate closed or weakened. Native direct model performance and semantic accuracy remain unverified; translation, wider ASR/speakers, provider access and whole-machine resource qualification remain unresolved.
