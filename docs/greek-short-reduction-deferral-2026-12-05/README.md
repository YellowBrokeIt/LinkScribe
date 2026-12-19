# Defer short exact-source reductions when later capacity is sufficient — 2026-12-05

Parent: a9de3be9a320d1947e13ae36406007b3ae07da31; draft PR #2. The exact candidate source archive was independently recovered from artifact 15918688248 and verified against its manifest: inner ZIP SHA256 590cb85f3d304a0b1c16108823226321ac21449588e800773daed477b9394fd9.

## Actual failure

Independent QA [47487228524](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47487228524) finished: fresh Linux installation, API (Python 3.11 and 3.13), real file upload/Whisper/SQLite/exports, and actual translation passed their execution checks; summary failed. Cross-platform, browser and archive installation passed in separate workflows. Translation completed all 12 cases (9 automatic passes, 3 reviews), without semantic approval. Summary completed five of six structural cases; the long Greek case failed after 701.009 seconds, saving the transcript and a warning.

Actual summary artifact 15920091357: ZIP SHA256 24c5609a7fabba7ac6d989e1b379aaac1111da2b644a4e2a56c02f8b185a8356; summary-evaluation.json SHA256 3e32cb87f2ede6adeaf6939810426434ed9cb77624eac8f4bf3c16f323eb73cd. The first 923-byte reduction returned two facts (275 bytes). The next request attempted to reduce an already complete, attributed 212-byte exact selection about the evidentiary limits of captions. Its two generated facts were 100 and 69 characters; the cap-sized one ended with a truncated word and the other introduced a different proposition. Existing admission correctly rejected them, but the numeric fallback correctly refused to discard an only source note. The request took 20.578 seconds and the summary failed, although a later unprotected group had enough estimated compression capacity.

## Implementation and local evidence

In compact Greek reduction only, defer a single uniquely source-bound note no larger than the existing 300-byte planning target when later unprotected groups have enough estimated capacity to meet the remaining byte excess. Retain the exact source text in order. Never count protected contexts in that estimate; real output sizes, existing progress/round limits and all response-admission checks remain unchanged. The independent evidence observer reconstructs the planning decision. No provider, model, decoding, acceptance threshold or version change.

The focused actual-response regression failed against the parent with the observed compact-reduction error. The candidate selected translation/summary suite passed 993 tests in 4.17s, including ten new focused tests. Boundary tests cover exact UTF-8 capacity, insufficient capacity, protected/ambiguous/unbound selections, overlong and multi-note groups, absent excess and combined capacity. The complete local suite could not collect because yt_dlp is unavailable; this is not a full-suite local pass.

Offline transport replay of all six actual parent cases matched 41/41 requests, including the actual final failure. Candidate matched 39/41 historical requests up to divergence, reproduced all five earlier results exactly, and replaced the failing 212-byte reduction with a 1241-byte reduction of a later group. A synthetic later reduction and synthesis produced a 3158-byte synthesis input retaining the exact caption statement, financial qualification and complete quoted-example context. Original source coverage and independent synthesis reconstruction passed; mutation of the preserved caption was rejected. These later responses are synthetic, not new model inference.

Tested code blobs: enhancements.py b307aeb67f9141d580cb548f5883615244e19f99; tests/evaluate_summary_quality.py d2c8c8170768acbfe0c8ee6627dbbf502e70a60c; tests/test_greek_short_reduction_deferral.py 9a179dc5feb9231607ee095033fccaa4a68da137. Release gate blob b32d941725ec527e030baf0276b585168cb8ce22 is unchanged.

## Limitations

This shifts compression to a later group, not a proof of speed or accuracy. The counterfactual input still lacks the exact reservation-versus-completed-event qualification, and the synthetic volunteer/date statements are not semantic approval. A larger reduction can cost more CPU and omit other facts. Actual exact-head inference and semantic review remain necessary. The previous volunteer-protection experiment is not included. Do not equate structural passes with fidelity or close any release gate. Broader permitted model alternatives, source-grounded content coverage, provider access and whole-machine resource fit remain open.

Exact parent translation artifact 15918919741 ZIP SHA256 212b6826b636d17124b543c43234a3af0cf6698a8e5cb578ffc56d5a3721a22d; translation-evaluation.json SHA256 f19f4a02814d1fe7d20ae7ad6e90fe98bb805e08426e7bd03eb98b5bbd3a868a.
