# Truncated source-copy recovery guard — 1 December 2026

Parent: ad1df2136c245863de5be0bf980231e08359ec7b. Draft PR #2. Version stays 0.3.0.

## Exact-parent verification

- [Platform tests](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46665796591), [browser](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46665796602), [candidate installation](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46665796552), fresh Linux, Python 3.11/3.13 API and actual audio upload all passed.
- [Independent QA](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46665796588): both real model jobs failed. [Translation](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46665796588/job/142707974463) completed 12/12: 7 automatic passes, 4 review flags, 1 error. [Summary](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46665796588/job/142707974521) passed 5/6 structurally. Long Greek took 1035.45 seconds and timed out during final synthesis (240-second request cap), after 12 map inferences. Original transcript persisted; summary exports were correctly absent. Neither semantic quality nor processing efficiency is approved.
- Translation artifact 15501020533 outer SHA-256 3fada66da5b522e4a13d75da2eb0ca92db4114624ddbd28d9e0a82dc2c438db9 and summary artifact 15500967623 outer SHA-256 06a23f4645fdef676e3bb6eb02835ffa08b537d276cba575ae8b1a57752f1595 match GitHub metadata. Extracted translation report SHA-256 52c87ed422cd63af867a492afe3eed230212b11dd253eecb6aece7c2d3c54fd6; summary report e96a1cfab4ce664005843a7d88bf50570b984aeee80ee4f89545f1bba50286ea.

## Observed failure and candidate

The long English-to-Greek archive case returned a near-copy on its first inference, then an incomplete source-language copy on recovery. The retry contained 59 letter runs, an exact prefix of the 122 source runs, and corrupted 17 into 1:17. Because the old detector required equal counts, three further expensive fragment inferences ran before final numeric validation rejected the translation. No partial translation was saved. The new guard retains existing script and prose checks but also rejects a shorter exact prefix/suffix of at least 20 letter runs. On the initial request it can use the existing shared single retry; after the retry it stops immediately. No model switch, extra request allowance, changed source, reduced quality threshold or fabricated output. This is a fail-fast correctness/resource improvement, not a successful translation. Arbitrary incomplete translations and semantic errors are not all detected.

## Local verification

Exact-parent candidate artifact 15497725094 outer SHA-256 bf0ef1ca5f2bd560d419ccf7b1bf7b263ded4cae3603246431f793d43837c290 and inner source SHA-256 88bdec8d4ff7b739d50d39e2abcc40b0ac0a7833967c1824cac93eaa18997b14 verified against metadata/manifest. Parent Python blobs matched GitHub. Both first and second observed responses match regression fixtures exactly.

- Expanded focused suite: parent 19 passed/5 failed, candidate 24 passed.
- Selected translation, Marian and feature suites: 474 passed. Both changed Python files compiled.
- Screening 24 parseable actual inference responses found only the observed new trigger.
- Exact full failing-case offline replay with actual responses: parent 5 inferences and late numeric error; candidate 2 inferences and early source-copy error, source unchanged. The three skipped calls took 374.037 seconds in the recorded run; this is historical timing, not a new speed benchmark.
- Tested Git blobs: enhancements.py 0a09a61ee4885e237e108e9d46ed16362074761b; tests/test_translation_near_copy.py 6d06da9e0e9841ea03c253f46e98dfbc007a5e1b.

No new actual inference or full local platform pass claimed. Final Greek synthesis latency, bilingual semantic accuracy, provider access, broader ASR/speakers, resource limits and packaged installation gates remain open. No acceptance gate weakened.
