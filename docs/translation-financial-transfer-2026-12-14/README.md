# Financial transfer meaning recovery — 14 December 2026

Exact parent b3fa12e9665a9f8142c0f1791945b1fe672e49d8, draft PR #2. Source archive artifact 16760473929 recovered, manifest commit and inner archive SHA256 ddf02b9cf19e26b258bb9ba8e5bba8d8427c87b79bbcb3c9705145a9477f5958 verified. Parent enhancements.py Git blob 4756879d576386c46f6f817b1f7a95eb0b80424e and SHA256 410bab7ec566ad4c6fbb7d0f0c6e9b5b5c0cb833107547b2d36ea38c1298447a match the actual translation artifact fingerprint.

## Actual exact-parent results

[Platform](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49308317502), [browser](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49308317480), [candidate archive](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49308317487) passed. [Independent QA](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49308318741) passed fresh Linux, both Python API jobs, real upload and native translation execution. Translation artifact 16766740035 ZIP SHA256 95c5b371c12ea8e102cc3b90b092e51b6d2d1b386691044f5a3efc6fc95b5021: all 12 cases completed, 9 automatic passes, 3 reviews, no errors. No request in that captured corpus used the previous new framed sentence regex; the long English-to-Greek case completed on another path and still contains severe grammar, actor/action and name errors. No native grammar compatibility or semantic approval is inferred.

The actual Bitcoin case again lost a satoshi unit on the initial response. The isolated retry restored 500 sats but still called the separate financial transfer an αποχώρηση (departure), despite preserving 5,000 and 500 sats. This changes transaction meaning and was admitted by the parent. Both actual responses are covered by the new regression. Greek Bitcoin spelling and other grammar/name defects remain.

Summary artifact 16763831852 ZIP SHA256 965f3f80447dcaeaef5e865dd91b617c6257cfe5fdc9ff1528436dd1423da634: the Greek quotation/correction response repeated facts, exceeded the existing 644-character admission ceiling and was correctly rejected, preserving source and exports. 4/5 direct/other structural cases passed. Long Greek artifact 16765552198 ZIP SHA256 9298996c6308aff4d02832280bb744e50356e7cc2c6c385912d938b861c13f36: structural pass at 720.342 seconds; overall 5/6 structural, combined summary gate failed. Meaning remains unapproved.

## Candidate

Add request-local guidance only for an explicitly amount-bearing English transfer. Match an immediate parseable financial amount, not a later unrelated fee, using the existing monetary signature. Reject an observed Greek departure noun tied to a matching amount; do not infer conflicts when actual departures/withdrawals are discussed in the same source. Scope is deliberately narrow; no general financial semantics, no guessing or replacing model output.

Use the existing shared single retry for an isolated complete entry only when numeric/financial values remain admitted and the neighbors pass existing checks. If the unit-clipping retry is already needed, its request includes the same transfer guidance, and the recovered reply must pass the final transfer check. No second recovery; no extra inference on successful replies. Fragments are not retried as whole entries. Original source and metadata preserved. Existing model, generation settings, schemas, resource limits and acceptance requirements unchanged.

Local Python 3.13.5: 19 new controls passed; parent 5/19 (14 failures including missing new helper; actual admitted response explicitly reproduced). 110 focused combined tests passed after resolving diagnostic precedence and fragment timing regressions. 1328 selected translation, financial and Ollama tests passed (10.65 seconds). New reference response is synthetic; old two native replies are exact captured content, not fresh inference. No full application/native model verification or whole-machine resource approval. Direct clone DNS unavailable; verified recovered archive used instead. No manual dispatch. Version 0.3.0, no gate closed.

Tested Git blobs:
- enhancements.py cdca6433cfff044398171e3ce333f03d4a3e8ea6
- tests/test_translation_financial_transfer.py 2a82e46671e0b10947066b8b47787f3368db2ce8
