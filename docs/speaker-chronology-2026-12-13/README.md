# Speaker chronology admission — 13 December 2026

Exact parent: 9b1e9f963455fb36298370b80b0bf83fe3a92513, draft PR #2. Recovered actual candidate source artifact 16671342307; its manifest binds the parent and inner SHA-256 9e29c3c984a105bec7cbc568f5cedb49296e5be5ef88374716cf4c66f76de7b7. Parent enhancements.py Git blob independently matches 5d866b2b4c10c09cc2ebbf376e80a52dd27134bc.

## Reproduction and correction

Constructed valid ordered source segments and optional word timing/acoustic turn evidence. The existing per-word jitter tolerance permits reverse starts even when original intervals do not overlap. Overlapping source intervals can also split into reverse-start groups. A submillisecond within-group reverse start was silently accepted. Actual application save reported done, but the real library backup failed with BackupInconsistent: Backup source timestamps are not in chronological order. Parent focused suite: 4 failed, 1 passed (equal starts control).

Keep original source intervals for groups whose optional word evidence would violate nondecreasing start order, using the previous accepted unit and next original segment start as bounds. Check internal starts too. Whole-segment speaker assignment uses the same acoustic turns; unaffected valid word-level groups remain. Equal starts remain valid, no sorting, shifting, additional inference, new model, threshold or storage change. This conservative policy may retain a whole segment even when combining same-speaker word units would have avoided an inversion; it deliberately does not rely on inferred labels to guarantee chronology. It assumes already ordered source segments, as required by the existing ASR and backup admission contract.

Candidate focused 5/5 (0.52s). Combined 145 tests + 24 subtests in 5.06s across speaker chronology, word admission, unit capacity, integration, persistence, turn coverage, evidence bounds, backup alignment, export selection, source order and highlights. Actual app save, API read, TXT/VTT downloads and backup/restore to separate SQLite file passed using synthetic timing/turn evidence. No fresh native speech or speaker inference, real browser or whole-machine resource qualification on this candidate. No automatic repair of old records. No gate weakened or closed.

Tested Git blobs: enhancements.py 4ff94a58ff9c28c2313a80997309123622a92a87; tests/test_speaker_chronology.py 8119e2056557912da172edefef11fb6a40796f9c.

## Exact-parent actual hosted results

- [Independent QA 49103065557](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49103065557): both API suites, fresh Linux installation, real file upload, translation and long Greek summary jobs completed successfully. Summary job failed the Greek quotation/correction case at 167.582s; downloaded artifact 16671409535 confirms oversized direct summary warning, original transcript preserved. Overall combined summary check failed. No semantic approval.
- [Live sources 49103065609](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49103065609): downloaded artifact 16671856897 and inspected actual acquisition events. Both YouTube fixtures require sign-in verification; Vimeo requires logged-in client; Dailymotion returned No video formats found before recognition. No actual success in this run, so mixed batch and restart not exercised; exact silence and white noise passed. Prior Dailymotion success remains historical only. No restriction bypass or redundant manual rerun.
- [Browser 49103065591](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49103065591), [candidate artifact 49103065559](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49103065559) and [platform tests 49103065571](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49103065571) passed at exact parent, not at this candidate.

Version remains 0.3.0. No release approval. Continue actual speech/language quality and provider qualification work.
