# Initial count terminology: 21 December 2026

Feature PR #2 was at 980a085e2a52b95c4acc83c0be92bf2135d8ce8d. Browser repair 2cc266c047474f4f01bdf4aab858cc1a183c5184 is now promoted by non-force expected-head fast-forward. Actual scoped browser job 156671714112, run 50770495837, passed on f64dcaa782822ebf0b63cf4fa68a0c91efc74f54 (only difference from promoted commit: review-branch workflow trigger). Logs show 98 Python passed/3 skipped in broad regression step, both Node steps passed, all 38 named browser checks passed, including real upload, library, backup, edits and speaker-highlight presentation. Artifact 17424033922, runner SHA256 0c2ed9b6a65dc9ee27e26cc3708b29d30b05ddce08c4c3e02491ea773ef6a6e7. Stable 71812b370eeb49774a465331290442a817eeb49a unchanged.

## Actual failure and evidence

Exact-feature native jobs in run 50769111724 completed unsuccessfully. Translation: 8 pass, 3 review, 1 error; not semantic approval. The long English-to-Greek archive failed because the ordinary first response said Maria spoke 17 recordings instead of counting 17 recorded interviews. The existing final count guard rejected it. The exact first system prompt had no counting guidance; the existing hint was reserved for a later specific framed retry. The ordinary request had already completed with no retry admission. Both remaining Greek summaries failed: direct quotation/correction returned 857 characters vs existing 644 limit; long photo archive introduced unrestricted use in a presentation-specific permission and the existing guard rejected it. Combined summary: 4/6 structural. The original source records survived. The long Greek evaluation took 1710.092 seconds and sampled 4848 points; peak combined RSS 4236.1 MiB, PSS 4210.4 MiB on the ~15.6 GiB host; observed OOM counters unchanged. This is not whole-system 7.3 GiB qualification.

Downloaded original artifacts and independently matched SHA256 to the runner logs:
- translation 17424824253: ecf221a28ffaf9ad4c4081ce8883a316229f2a5a4b2fb48a08f8bc56723115ff
- short summary 17424048852: 86e1f55f5648d0ffe046349d514f04a11beb8a9be43cb1cc7047587b79b6acd2
- long summary 17427646477: dbe0db2efc2619bba7cafe368a25d3e9a0e67301efbac7718dde93d6122c3656
- recovered source archive 17424016015 inner ZIP SHA256 1d31e25b6160fd4112ce17f5273223a8ea8c0817cb8590ae81e41de5c7a6a6e0; exact 980a085 manifest. The promoted browser-only delta does not touch the five tested files.

## Candidate

10c6c00eee034422c9cc3e1b15e487fb2cffb56e applies positive completed-enumeration guidance to ordinary English-to-Greek request batches, using the existing sentence-local count recognition. No new retry, no changed output text, no threshold relaxation, no new model or resource budget. The existing framed-retry prompt is unchanged. An initial approach sharing the hint with the framed retry broke frozen request bindings (16 failures) and was rejected; the final narrow change left the native recovery probe unchanged. Three maintained replay tests remove exactly the one newly admitted first-request guidance block before verifying the original historical fingerprints, and still check all remaining fields. Actual previous bad reply remains rejected, synthetic corrected reply accepted; no claim that the real model follows the new hint.

Local actual Python regression: 82 focused controls passed; 1577 selected translation/dense tests passed in 15.84s. Eight new controls, seven context cases and one actual-error/synthetic-correction transport control. Exact tested Git blobs:
- enhancements.py 2d59b41bf533b5b49bccc0ddef37531666fa3ea7
- tests/test_translation_counted_objects.py ae86289c9ea4c874f4b13643e7aa600559edebd0
- tests/test_dense_recovery_current_integration.py 1b95cb40ab7746abdff699505579aeccd39b4ed4
- tests/test_translation_permission_sentence_retry.py 469a1514eed20a9912aa6b55799f2228e47db1b4
- tests/test_translation_surplus_number_recovery.py 6d3c5b557c15ba10370689b28b967c9e4c691ebb

Published candidate on isolated review branch. This follow-up adds only evidence and a branch trigger for the existing targeted native archive translation workflow, retaining pinned runtime, model, 20-minute job limit, original selected case and all acceptance gates. Do not promote the trigger-only workflow change. Review actual candidate language outputs before integrating the five-file delta. Greek summaries, live-source restrictions, acoustic timing, long-recording resource fit and independent full quality remain open. No v1.0 claim.
