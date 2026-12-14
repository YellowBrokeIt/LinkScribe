# Batch timestamp read isolation — 14 December 2026

Exact parent f33345753d3878d3aaf22099d29e4e5e0a9045c0; draft PR #2. Source archive artifact 16725679431: manifest commit matched and inner SHA256 87b5dff2e9415bd8e04c25d5886dbe94eca0ffa047bc270972d2ec2d410199b2 verified. Direct git DNS failed. Parent batch_store.py and app.py blob hashes matched GitHub.

## Reproduced defect and correction

A malformed parent creation/revision timestamp in SQLite caused the history and startup recovery queries to abort before other batches could be read (real OperationalError: Could not decode to UTF-8 column 'created_at'). Non-numeric, negative, infinite and BLOB values also escaped the journal read boundary. Project timestamps through the existing library finite nonnegative native-number SQL contract. Unknown creation times sort after valid times in both history and pending recovery; tie-breaking is deterministic. Do not invent timestamps or infer processing state from them. Expose a distinct timestamp notice in history, batch progress and the ZIP report; existing status, source/options/identity and transcript validation remain unchanged. No schema migration or raw row rewrite. Eligible pending work remains recoverable.

## Verification

New actual SQLite/FastAPI regression suite: exact parent 31 failed; candidate 31 passed (5.71s). Three encodings, two fields, five damage modes, actual history/detail/download HTTP routes and ZIP contents, valid peer records, ordering, startup recovery submission and raw journal snapshot checks. Selected combined batch archive/recovery/status/source tests: 97 passed (10.64s). A broader batch suite exceeded the local 45s execution limit at over 60% without a complete result; no broad or full suite pass claimed. Startup regression uses an intercepted worker submission, not native media retrieval. Tested Git blobs:
- batch_store.py 50e853ebc80a76c4e35159800d2f0275524ae0ba
- app.py 3fe58b958a84172b2316f1c800832041bc8e5fc5
- tests/test_batch_timestamp_recovery.py a1bc56720d6bd3801600da1a166c391f4a6d6a0e

## Actual parent hosted results

Platform [49234380594](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49234380594), candidate archive [49234380603](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49234380603), browser [49234380511](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49234380511) passed; browser log shows all 38 checks with real ASR. The previously failed pip installation recovered on this run, without claiming the retry was necessarily exercised. Independent QA [49234380499](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49234380499) API Python 3.11/3.13, fresh Linux and actual audio upload passed. Summary job failed, 5/6 structural overall. Short Greek quotation/correction response joined to 665 characters vs 644 ceiling, rejected after 169.357 seconds; original transcript persisted. Artifact 16727950933, extracted summary-evaluation.json SHA256 086acd762d548af50d42b514ab41aeda9a4c3922f437e184c286485b2ad60db0. Long Greek structural pass in 1121.762 seconds (artifact 16728692415), but malformed grammar and omitted details remain. English consent summary still omits recorder return. Translation actual job passed execution (artifact 16728515821); no semantic approval. No new native inference or full-machine resource approval, no acceptance gate changed or closed. Version 0.3.0. No manual hosted dispatch.
