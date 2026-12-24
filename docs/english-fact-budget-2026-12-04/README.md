# English structured fact recovery budget — 2026-12-04

Parent 82d023c7e32e9016429af779c195fde246dd5356, draft PR #2. Exact candidate archive workflow 47324778534, artifact 15836421770, outer SHA-256 abaecbebc769f2c498e4a05cd24cf3ba33c67addf95c4f7fe12b41b503f50bcf, inner SHA-256 db57a1aaed9472f1464c899d61925b5e6302a2feb75f375af0ac34fed355ea57. Manifest matches exact parent; direct git DNS failed.

Parent cross-platform push (47324778578), browser (47324778553), candidate installation (47324778534), independent Python 3.11/3.13 API/regression, fresh Linux and actual uploaded audio through PyAV/Whisper/SQLite/exports passed. Both actual language jobs failed in independent run 47324778552. Summary artifact 15837411814 ZIP SHA-256 d6f2d1e448d11f0b46f3f40f1b69d7fc720cfc268f29f19d4600b4a1a3730a6a, report SHA-256 39d8b8937e26c2aeaad5273b41931a1ce5bdc70145c7c13602f060c7a9f0ae57. Four direct summaries structurally passed; long English failed in 34.020 s, long Greek in 428.791 s. Translation artifact 15836104521 ZIP SHA-256 2478d2891900c289be1973666639259a6126ccf2c056bf901f1f5d8a5443a3a4; all 12 completed, long English archive rejected by numeric guard. No semantic approval.

English first regular map returned the same incomplete 420-character note. The new structured retry returned lengths 109, 138, 138. Last two items combined unrelated facts and hit the exact character cap mid-sentence. Despite normal JSON stop, the guard rejected all of them. Greek compact reduction still hit 220 characters incomplete.

Candidate replaces the hard-cap reminder in the English structured retry prompt with a soft 8–12 word target, one main fact per item, essential conditions/negation, and explicit avoidance of packing unrelated clauses. Same array cardinality, 138-character item cap, complete-sentence and duplicate guards, source, model, token budget, retry limit, final schema and independent acceptance criteria. The independent observer matches the changed prompt. No change to Greek. This is a targeted inference experiment, not evidence that the actual model has improved; fewer words could omit nuance.

Local verification: new focused tests 3 failed against restored parent prompt and 3 passed after patch; combined focused suite 28 passed; selected all maintained summary/translation test modules 853 passed. Actual original request reproduced by canonical SHA-256; replacing just the candidate retry guidance with original produces the exact old retry hash ba9785e443483b03ef3b40a637020a7dfc373788220ab83d0320ecb4aed54839. Replaying the actual incomplete reply still fails closed, exactly two inference requests and one unload, untouched source. Existing synthetic successful structured recovery remains passing. No new native inference or full-suite claim. No redundant manual hosted dispatch.

Tested source blobs:
- enhancements.py e5e15726876e6beb25ca5befd0bfdb81bcd03de6
- tests/evaluate_summary_quality.py 94b11f75a756d652eee415f70de67ea19d0e6e8c
- tests/test_english_summary_fact_budget.py 1c50023708dc661522a88562038d7566d8af9af7

Version remains 0.3.0; no release gate weakened or closed. Actual candidate inference and semantic review, Greek reduction, live provider access and whole-machine resource verification remain open.
