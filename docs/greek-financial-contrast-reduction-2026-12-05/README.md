# Preserve exact qualified financial contrasts during compact reduction — 2026-12-05

Parent: 532975e2e4cbfebe5c445ff725d31f504eed433c, draft PR #2. No release gate or version change.

## Exact parent failure

The platform push and PR workflows, browser, candidate archive installation, independent Python 3.11/3.13 API, fresh Linux and actual Whisper upload/export all completed successfully. Independent QA [47478080904](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47478080904) translation job succeeded, but this is not semantic approval. Summary job 145542620754 failed: five of six structural passes; long Greek archive case took 1223.39 seconds and saved the transcript with a summary timeout warning. Actual final synthesis timed out after 240.102 seconds; server logs show 2437 input tokens, 92.05s for the first 2048 input tokens and generation reached 692 tokens before HTTP 500. The final prompt was 3179 UTF-8 bytes.

The actual compact map selected the complete two-sentence €215 approved cap / €128.40 unaccepted estimate, including speaker attribution. The first reduction accepted two syntactically valid generated facts but dropped BOTH amounts, replacing them with meeting-opening / 96-file statements. The second reduction also omitted the confirmed-vs-interested volunteer distinction. This is separate from the final timeout.

Retained summary artifact 15916058059 ZIP SHA256 1083723121d3a0c7de5a3f779b71716b6199f06a068ce84c136c1617c84d3603; summary-evaluation.json SHA256 4a6f428e32b95e0f4f78cd76cba743a39ccae11c75765d2ee48f160705aa88eb. Candidate source artifact 15915350783 manifest identifies the exact parent and verified inner archive SHA256 51b5c341b28da3c0fc0a3ed5cf69518ef4212db5d57469ac3f373a336556eb8d.

## Implementation and verification

In compact Greek mode, a uniquely source-bound whole unquoted selection carrying two distinct simple explicit currency amounts (normalized for leading zeros, spaces and decimal punctuation) and a negative qualification is protected from later reduction. The original source and speaker attribution reach synthesis intact; other notes follow the existing bounded chronological reduction path. No new retry, model, input cap, generation limit or deadline. If the retained notes cannot fit, existing progress and size checks still fail closed. The independent evidence observer reconstructs the protection from actual map choices rather than trusting application output.

Focused regression reproducing the actual map choices failed at parent (financial pair entered the lossy reducer), then passed with six additional positive/negative controls (7/7). The selected translation/summary suite passed 988 tests in 5.91s on the downloaded source candidate. Local full application suite and fresh model inference were not run.

Offline counterfactual using the actual parent artifact matched all 12 map requests after normalizing only local test model name/thread fields, replayed actual responses including the length and quotation recoveries, and exercised three changed reduction inputs (923, 212, 882 bytes) with synthetic responses. Final synthesis 3126 bytes included both actual amounts and the unaccepted-estimate qualification; independent source and synthesis observers passed. Removal, amount mutation and negation mutation rejected by focused controls. The parent had two actual reduction requests; the candidate can need more, so no latency improvement is claimed. Synthetic later replies do not constitute a semantic pass, and the volunteer distinction still requires work.

Tested blob hashes: enhancements.py 9145f5f98e51494b4254698c930a9ef52e1dd605; tests/evaluate_summary_quality.py 9d6166330028eb7c8f9f3702c441ae5da90f2865; tests/test_greek_financial_reduction.py c9daf36aa529343408c5d26a717de6f7ae5f9cca.

## Limitations and continuation

Protection is deliberately narrow; it is not an amount parser for all currencies/number formats or a general semantic ranking system. It can preserve a less-important contrast and increase reduction work; the model may still omit or misstate the protected statement in its final answer. Fresh exact-head model evidence is required, as are semantic approval and broader provider/acoustic/resource gates. Do not equate structural passes with fidelity. No additional manual hosted rerun dispatched. Continue investigating final synthesis latency and broader model alternatives rather than treating this safeguard as a complete solution.
