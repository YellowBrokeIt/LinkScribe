# Linear-time fixed-text timing conflict recovery — 2 December 2026

Exact parent `f0033e3df929d70f7cfc3dbc4dcd58362b9ff2ef`, open draft PR #2. The exact-parent [platform workflow 46913379709](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46913379709) completed successfully.

## Defect and correction

A valid baseline with a one-segment-at-a-time cascade of optional timing conflicts causes the existing synchronous rollback to scan all adjacent intervals repeatedly. This is quadratic work even though the original text and timestamps can be recovered. The candidate restores the same simultaneous frontier, never revisits an already restored endpoint, and checks only adjacent edges whose endpoint changed. An unresolved edge must touch a newly reverted endpoint because the baseline is prevalidated as nonconflicting. Each endpoint is restored at most once; including initial baseline and candidate scans, at most four times the segment count in edge checks. The tolerance, validation, exact text, chosen rollback set, original source, uncertainty and model policy are unchanged.

## Verification

Direct Git checkout again failed DNS. Exact relevant parent/candidate functions were executed locally with the same standard-library imports and exception class. Extracted source from _conflicts through resolve_interval_conflicts (trailing whitespace stripped) SHA-256: parent `17f180c2df89f291f22525792b62154afe3ac3cb20737ebaf1627bfb03af7820`; candidate `6fafc8fc2ca998def80ae92a9718c062b76c04906488004af6dcf4d1173961a2`. Regression file SHA-256 `4a7d7c66e16abd7a300a6eb9773f4ef97d2be90bf08412c49e949584fa095615`. FNV-1a fingerprints crosschecked before publication: 23d71e66, 7689d993, a79c2f68.

Parent: 1 failed, 6 passed (249,999 checks exceeds 2,000 bound). Candidate: 7 passed. Includes 600 seeded randomized equivalence comparisons with an independent copy of the original full-scan algorithm, no input mutation, no-conflict word retention, and four unchanged invalid-input rejection cases.

Synthetic cascading conflict benchmark, one local wall-clock measurement per size (including deep copy, validation and counting wrapper; not inference or whole-machine resource validation):

| Segments | Parent edge checks | Candidate edge checks | Parent seconds | Candidate seconds |
| --- | ---: | ---: | ---: | ---: |
| 500 | 249999 | 1995 | 0.0250 | 0.0041 |
| 3000 | 8999999 | 11995 | 0.7925 | 0.0240 |
| 30000 | not run | 119995 | not run | 0.2715 |

The 30,000-segment case is within the two-hour physical bound and restored every original interval and all source text. The expensive parent cap-size benchmark was not run. No native timing/model inference, full app or browser test of this candidate; no manual redundant hosted run. Exact-head full tests, semantic quality, live sources, broader speech/speakers and whole-machine resource limits remain open. No release gate changed.
