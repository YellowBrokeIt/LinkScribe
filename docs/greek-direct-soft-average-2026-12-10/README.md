# Greek direct-summary soft budget and conditional paraphrase — 10 December 2026

Exact parent: `f38afb30e4504b540e38bdd71a252a6532453c87`. Version 0.3.0; no release gate weakened or closed.

## Actual evaluation

[Independent QA](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48592275909) passed both Python API suites, fresh Linux installation, real file upload and the translation job. Parent platform tests, browser QA and candidate archive workflows also passed. Translation job success does not imply semantic approval. The independent real summary job failed: English 3/3 structural, Greek 0/3. Direct workshop and quotation outputs exceeded the existing aggregate ceilings: 706/654 and 742/644 characters. The workshop output also again falsely reported a conditional future postponement as completed, with an omitted article and reversed clause ordering. The old guard missed this grammatical variant; length rejection prevented persistence. Long Greek failed after 1234.767 seconds and 20 inference requests; one actual reducer dropped the selected volunteer confirmation/pending contrast. That reduction problem is not fixed here.

Summary artifact 16430446039, ZIP SHA256 `8c5725d586561c61174a5620d40fc7f4ee5eea45930db1f112cf643280297386`; evaluation SHA256 `b59a7edc68455dc18f3d326423a614ba65490629665bab0d8f1c690bc56c3abf`. Workshop content SHA256 `42d84682a8948162a809d9c41b4536229471e297142722d0e5e948bca21bbf26`, quotation content SHA256 `f9140a6f7f113f87ae50afc8eff77052db869616d7fdadeb387c707acc20ae37`.

## Change

The direct Greek generation prompt formerly advised up to seven sentences ideally below 180 characters each, inconsistent with the roughly 515–523-character target for these inputs. It now gives a soft per-sentence average at the maximum sentence count, calculated from the existing joined character target including separators (72 and 73 characters for the two cases). It does not impose a new hard grammar cap, change source, model, options, timeout, schema, admission ceiling or release requirements. The older isolated count-budget probe still replaces this guidance with its own trial prompt; its grammar and validation are unchanged.

Extend the conservative conditional-status check and independent evaluator to tolerate omission of a definite article immediately before the final condition word and match a condition-first clause after a conjunction/comma. Preserve the exact remaining condition words, subject, polarity, and exclusions for quotes/questions or mixed past source. The observed false clause is rejected even in a counterfactual shorter summary. This is not a general tense or semantic classifier and could miss other paraphrases or misread some complex clause contexts.

## Verification

Recovered exact parent source archive artifact 16427366742, inner ZIP SHA256 `79aff2f3192643f8ad328171b9eaef2e6dd790d3c66cedd9bde0dd57da19b399`. All seven report source hashes matched. Actual direct Greek transport replays: both old responses still rejected for length; each replay matches both captured requests except the inference system text; source, options, timeout, schema and unload unchanged. No fresh native inference. With new tests, parent 33/40 and candidate 40/40 across direct prompt and status files (seven formerly failing controls); 62 combined with the older count-budget trial; 580 selected local summary/Greek tests pass. No full local application/native model test in this checkpoint.

Next: inspect actual candidate inference, investigate a bounded approach to preserving selected long-form Greek contrasts without repetitive lossy reductions, assess all semantic outputs, and continue remaining provider/ASR/resource gates. This change may not improve actual model output and tighter soft length guidance could omit important facts. It is not a gate closure.
