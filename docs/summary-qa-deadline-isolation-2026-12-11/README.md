# Summary QA deadline isolation — 2026-12-11

Parent production checkpoint: c9c7a7bcc96acac577b0d2ac2b3b4c0660f087aa. No production changes. Stage on a separate review branch to preserve the active feature verification.

Actual baseline: https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48671299200 (summary artifact 16471050172). Three English cases passed structurally, both direct Greek cases failed oversize, and the long Greek case was incomplete after 1303.249 seconds; the final request disconnected at the shared 35-minute hosted deadline (HTTP 500 at 23:56:46 UTC, cancellation at 23:56:47). There is no native completion or OOM evidence.

The workflow now allocates the long Greek case its own 35-minute job, preserving all six original cases, translation coverage, maximum parallelism of two, actual model/runtime/options, per-request limits and original evaluator criteria. Separate artifacts preserve each report. A lightweight join verifies exact current revision, source and corpus hashes, disjoint complete case coverage, fixture identities, matching model/runtime/options/limits, all existing structural checks, and native response evidence. No synthetic full-corpus report is created and semantic quality remains unreviewed. A failed, cancelled or missing shard cannot pass the join.

Local verification: 28 focused tests, 664 combined selected Greek/summary/QA tests passed. Actual cancelled baseline artifact rejected as incomplete. Synthetic verifier test fixtures are not inference evidence. Tested blob identities:
- workflow 37e641e3ee5852b978f1da2ab035430469d40534
- contract tests 3b21ab0fd5c3acb23954300c903ca6c620e3e973
- verifier 234a804aaac6083dbf575f43ee81bcf4054ce2c3
- verifier tests dbebb9738cfa6e461b05d9dad3c3ea34a5c5825f

Not hosted-tested, not integrated into feature, not a Greek quality fix. The additional job may incur duplicate model setup cost. Native model dependencies unavailable locally. No release criteria weakened or closed. Before advancing feature, inspect active exact-parent QA 48681128841, confirm branch head and ensure no competing run; otherwise rebuild on newer verified head. Do not trigger duplicate hosted work.
