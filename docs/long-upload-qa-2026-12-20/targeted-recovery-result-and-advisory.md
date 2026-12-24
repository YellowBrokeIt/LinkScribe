# Targeted native recovery rejected; bounded review notices integrated candidate — 21 December 2026

Read exact feature head 45b70c456f2fa63f7c1ff0bb97652eae673a4490, release gates, draft PR #2 and the newest targeted-recovery record before changing code. Do not promote the targeted decoder experiment. Actual [native run 50721065163](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/50721065163), job 156513191485, passed all 40 preflight tests, installed pinned dependencies and verified model preparation. The native screen exited 1 after 35.290 seconds at four CPU quota, 7838314496 memory bytes, zero swap; actual Python peak RSS 1023766528 bytes (not whole-system RSS). Model revision 536b0662742c02347bc0e980a01041f333bce120; faster-whisper 1.2.1, CTranslate2 4.9.4, NumPy 2.4.6, PyAV 16.1.0.

Downloaded [artifact 17404446060](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/50721065163/artifacts/17404446060), independently verified ZIP SHA256 698af17dbcf0c8c250bf148e0357c4222c4bb9bd519845c8299dd7b63fe83052 against Actions logs. targeted.json SHA256 d793aa8a68cb0c9e468d750f59d0dfa4c27217f622a56420b923b2291e80c86c; model.json SHA256 37e74366b9c5e74b72f85ac014cb4954754a6d886f3fa3087a938da299630e3e. Read raw hypotheses, edit paths, clocks, original warnings and controls.

| Case | Baseline S/D/I | Hypothetical S/D/I | Total errors | Baseline / added seconds |
| --- | --- | --- | --- | --- |
| English 90 words | 0/35/0 | 5/25/1 | 35 -> 31 | 6.896 / 1.695 |
| Greek 146 words | 26/23/4 | 32/0/4 | 53 -> 36 | 14.374 / 4.741 |
| Noise-seeded English 90 words | 0/35/0 | 0/35/0 | 35 -> 35 | 5.535 / 0.000582 |

Captured proposed text (not accepted corrections):
- en 43.36–46.96: Then lock us in to the lead and singing the potions.
- el 44.04–50.04: Κάποια φεστιβάλ παρέχουν ειδικούς κατασκοινωτικούς χώρους για οικογένεις με μικρά παιδιά.
- el 52.7–57.7: Είναι το 5ο Προσορινό Εκλογικό Συμβούλιο του Μαρτέλη μέσα σε 4 χρόνια.

English stretched repeat at 15.92–39.52 was not eligible for targeted recovery because expansion overlapped another cue; quiet tail proper names and content were incorrect. Greek recovered omitted regions but introduced substitutions. Noisy input retained the original exactly. Synthetic tone crop returned AssertionError (the captured report does not identify which internal assertion or any native text; do not misstate this as a proven hallucination); noise crop returned NoSpeech. The unchanged non-speech screen failed. No automatic replacement, no retry of this rejected decoder design and no weakening of the existing per-edit fidelity screen.

## Candidate product work

Recover the independent advisory-only coverage branch f9fc6bc55bfe30d8ebe763d1409f86ac2c0c8f5d, exactly two commits ahead of the feature parent, not the rejected targeted branch. Its unchanged app.py and original coverage module are the exact files used by the completed native run: SHA256 ef6716d02bb4844d60f9dcf9cea8d471d2d1e0a9e60654a9b130f0c673ad199b and 56fa72e7b1c0d64eea4ba5af1c2b318c38ff19f07cd492acbcb4d46cbc97a327 respectively. Actual native baseline warnings identify review intervals in both languages; no warning on noisy speech despite errors. These warnings do not prove completeness or identify speech with certainty.

Fixed the advisory's silent truncation: show the first three possible review areas, explicitly disclose when additional detected areas are not listed, retain the exact prior warning when three or fewer. Existing bounded review_regions contract, recognition calls/options, source and timestamps unchanged. Tested local archive from artifact 17364649105, manifest commit ee46ab444e01700a479af464b7f2cfb488c5ac18 and inner SHA256 50f78d8e1e9e2b8dbbc3165b7e8799d47a043f67cd97d9bfdfa740abee6329db. Exact feature differs only in five QA/workflow/docs files. Reconstructed advisory app and archive tests matched exact branch blobs. New regression: parent 3/6; candidate 6/6 including actual upload worker/SQLite/ZIP at simulated native boundary, exactly one recognition call, original text and processing metadata unchanged. Combined selected regression 48 passed with one real PyAV test failing due to missing local av; separate storage/archive/backup-warning selection 103 passed plus 10 subtests. No hidden skip or full local native claim. Constructed two-hour PCM with ~1,439 separated groups: warning generation 0.0784 seconds, 219 UTF-8 bytes, not a transcription benchmark. New module Git blob c4cff3b0a2a401527858271cb616e79fb0d7c826, regression file 18c1b67b0a7d88edcb62d1552a2b419db5a8e2ea match published and tested bytes. Direct Git DNS unavailable; connector used isolated branch and expected-head checks.

Candidate may be integrated into draft PR only for exact-feature qualification, never stable promotion. Browser, full native workflow, installation and the documented quality/resource gates remain unapproved. No fresh native rerun solely to reproduce a known failed candidate. No acceptance criterion or version change. Next inspect new feature checks and work on genuine acoustic/model quality and provider-access limitations without automatic transcript replacement.
