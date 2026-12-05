# Short unchanged translation clauses — 2026-12-04

Parent: 414a8fd4f9f9de0b968331d40c9478434916bbcb. PR #2 remained open/draft and its head matched the feature branch when work began. Exact source was recovered from candidate artifact 15884437390 (outer ZIP SHA-256 38e4d7df181b5f528ac1f6197614453f10e8cc45a1ead26f05fe5f6204d1e36f; inner archive a7cd9156ab3a9e552373773cb89ecdfc45a904bddfeff5759f4f5804ac982d36). Parent enhancements.py Git blob 74a9d96d8314275c039933d7afeb270a4c966ecd matched GitHub.

## Exact parent hosted evidence

- Cross-platform tests (push 47417096273 and PR 47417109913), browser 47417096274 and candidate archive/install 47417096357 succeeded.
- Independent QA 47417096278: fresh Linux installation, API Python 3.11 and 3.13, real upload/PyAV/Whisper/SQLite/exports, and real translation execution passed; actual summary job failed.
- Actual translation evaluation: 12/12 cases completed, 8 automatic pass, 4 review, 0 errors. Semantic quality remains unapproved. For example, the accepted audio terminology case mistranslates the original recording as "το αρχικό απομαγνητοφωνημένο". Do not confuse execution or automatic pass with semantic approval.
- Actual summary: 5/6 structural passes. Long Greek failed after 918.481 seconds; final synthesis request timed out at 240.101 seconds, after ten source maps, one map recovery, two reduction calls and normal unloads. The retained final request had no original closing-source block, and preceding reductions dropped material information. No OOM established and no successful summary claimed. Final synthesis has an unchanged 2048-token budget. Investigate loss of closing evidence and final-stage generation latency separately rather than increasing deadlines.
- Translation artifact 15886855899, ZIP SHA-256 b1a8c420afb248f1694e227ae2c3dc2e4671467ea44f6dcbacd2bdc9ac5c91cc; summary artifact 15889685142, ZIP SHA-256 d179da869a651e525e12fed25797a0ea7440242152c5045fe2aa77e2256c2726.

## Implementation and verification

Previous continuation explicitly identified short unchanged clauses escaping the mixed-result admission guard. The original detector required six lowercase source-script words. Synthetic controls show a model can return "It is not ready." or "Δεν είναι έτοιμο." unchanged beside a translated neighbor and have the whole translation accepted. Extend that detector narrowly to unquoted, three-to-five-word source-script clauses with explicit grammatical cues, without classifying all short terms. Existing isolated single-retry path and final admission now catch these cases. No changed token, deadline, retry, model, provider or release limit. No output substitutions.

New regression controls: parent 13/20; candidate 20/20. Selected maintained translation/summary tests (tests/test*.py filtered by translation|summary|spent_retry|isolated_): 908 passed. Tests include both directions, isolated recovery, rejected repeat copy, spent retry, final admission, names, mixed scripts, literal quotation, punctuation/digit/code-like negative controls. Original source dictionaries remain unchanged.

Offline replay against the actual parent artifact used the unchanged model name, CPU-thread option, exact /api/chat payloads and timeouts, including unload controls; parsed stored outer response JSON when necessary. Both parent and candidate matched all 43 requests across all 12 cases and returned identical saved translation arrays. This establishes no regression on these recorded replies, not new AI inference or improved semantic quality. The new short-clause failure is a synthetic regression from the previous identified admission gap; it was not observed in the latest actual twelve-case artifact.

Tested Git blobs: enhancements.py 7c0bbb8a7ddcbec70e3afff33969bf8bfb57f00b and tests/test_short_translation_copy.py 444ee960f4d7c50b8ab1c01eb5b61ed89f520606.

## Limitations and continuation

The heuristic is deliberately incomplete: short copied questions, single-word answers, copied prose inside translated sentences and many other grammatical forms remain possible. An unquoted title with ordinary clause grammar can be classified as copied prose. Known invariant names and explicitly quoted strings are not new triggers. The broad/full native application suite was not run locally; exact candidate hosted checks and fresh model inference are still required. Direct Git access failed DNS; use the expected-head connector update and verify published blob identities. Continue real Greek synthesis, semantic accuracy, broader acoustic/provider and whole-machine resource gates. No gate weakened or closed; version remains 0.3.0.
