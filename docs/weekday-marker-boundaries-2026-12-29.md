# Protected weekday marker boundaries — 2026-12-29

Parent cumulative checkpoint ddb84e62cc39d56dee4cff43d8c9273ddf461549; draft PR #2 head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Version remains 0.3.0.

## Reproduction and correction

In the existing Greek-to-English protected genitive weekday retry, two adjacent valid marker spellings passed the order check and were restored to concatenated English weekdays (TuesdayThursday). Extra brackets around individual markers and attached Unicode combining marks also passed. The existing error route in enhancements.py catches the ValueError and retains the original transcript. Require each exact ordered marker to be separate from letters, numbers, underscores, square brackets and combining marks. Ordinary whitespace, punctuation, slash separators, quotation marks, parentheses and English possessives remain accepted. No change to model, marker ledger, language defaults, generation budgets, provider policy or release gates.

## Local verification

Full exact parent translation_weekdays.py blob 7d8ba902bdd43ddf3d3e8f9d310319f552dbc429 reconstructed and verified by git hash-object. Candidate blob e8ed7493b877ea3369112d58fd6eaee398f38563; new regression blob 888916bbca40ef2e2c5270bee2d257a04e0d49d5. Existing tests/test_weekday_between_range.py blob 8ac3082d927e49908c4184cde40d2d66bee4e96b and tests/test_weekday_range_end.py blob 8804d3394ac8ab7813b52cb06996fa47e2f298b5 recovered and verified exactly.

New regression: 8 failures, 11 passes on parent; 19 passes on candidate. Combined pytest: 52 passed in 0.12s. Both new and existing test files exercise production functions directly. Synthetic model replies, not a fresh native inference. Actual current caller inspected (enhancements.py blob bc64751ee6d1de80135c62e5a351091f83d7c339), but full application not executed.

## Remaining blockers

Exact draft-head hosted workflows 51499765913, 51499765877, 51499765900 and 51499765927 failed; independent QA has no job steps and real upload/model jobs skipped. Fresh job-log request for 159155250232 returned HTTP404 BlobNotFound. Git clone retry failed DNS resolution. No fresh native speech, language model, provider, browser or packaged qualification; no release gates weakened or closed. Continue full source integration and native qualification.
