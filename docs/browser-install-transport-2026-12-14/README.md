# Browser installation transport recovery — 14 December 2026

Exact parent: 64ba0257574f05341437bedc2866b2378857b1cf; draft PR #2. Source archive artifact 16723332486, manifest commit verified, inner SHA256 2c72d86ff7e769880c020a62aca1cb5dfc54c3a86622a694c8d4b836fb6290c2. Direct Git DNS failed; source recovered from the candidate artifact.

[Actual browser failure](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49226568123), job 151440286438: pip 26.3 failed before browser installation with IncompleteRead(304960 bytes read, 7205 more expected). No Chromium checks ran. A single conditional retry without pip cache is now allowed for the exact observed transport error; both attempt logs remain visible, resolution failures and any second failure remain fatal. Browser steps, dependency constraints, model settings and timeout unchanged.

Local controlled shell verification: initial test harness had an unbound positional parameter, corrected and sudo stubbed; final parent 3/6, candidate 6/6. Combined independent QA contract tests 16 passed. Exact tested workflow blob ce4e5db09c3e4a4e0e4024b31001892b0b4c813f, test blob 74654011d61153035357b8c02ddb7bf3c6e5e039. No actual package network or browser execution claimed. No manual hosted rerun.

Exact-parent platform tests, candidate archive, independent API/Python, Linux installation and real upload passed. [Independent QA](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49226568187) failed; actual summary artifact 16724141441 gives four of five structural passes; direct Greek quotation/correction was oversized after 171.773 s. Long Greek artifact 16725481289 shows final request expired at 240.001 s, total 1100.907 s, source retained. Four of six structural passes overall, no semantic approval; translation job succeeded but individual translation output not reviewed in this run.

Version remains 0.3.0. No release gate weakened or closed. Browser recovery must still be verified on a real hosted run; faithful bilingual generation, source access, acoustic quality and whole-machine resource qualification remain open.
