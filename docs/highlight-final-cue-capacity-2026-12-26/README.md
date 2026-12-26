# Closing decision cue beyond topical capacity — 26 December 2026

Exact cumulative parent 207057e01e6d0293b519130b4e99de42c31fd54e, 50 commits ahead and zero behind draft PR #2 head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Read V1-RELEASE-GATES.md (acceptance and evidence rules) and latest continuation comment 8083469625. Recovered archive artifact 17728649153; outer SHA256 25a690b37fc0d68bcd4a869645a1e4ed585d7e182344666dec5aa866ed8247a4; inner SHA256 ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc. Reconstructed exact parent source_highlights.py (blob bd2ae574f9095c7142c7bcf63f9c15559a69030b) by applying the cumulative compare patch.

## Reproduced failure and correction

A closing passage with more than 192 distinct topical terms can lose an explicit final-decision cue from the capped ranking vocabulary. The existing closing-reservation logic then misses that passage even when its complete context fits the reservation and its independent priority is high. Constructed English/Greek administrative examples reproduced this; the parent selected only source indices 7 and 11 instead of including closing index 12. This is a new synthetic regression, not a reported real user's missed decision.

Candidate uses the existing capped topical set first. Only if the closing group is unselected, has sufficient priority, fits the unchanged half-budget and segment cap, and the topical set is saturated, it can stream the original group's words to locate an explicit closing cue. No new terms retained, no text concatenation, at most 12 KiB of admitted source text for this additional scan. Same closing reservation, ranking, exact text/time source binding, dependency grouping, existing budgets, and warnings. Nonfinal controls remain unforced. As before, this heuristic cannot guarantee arbitrary semantic coverage and a selected closing group may displace other optional content.

## Verification

Python 3.13 Linux exact production parent: focused 2 passed/4 failed; candidate 6/6 passed. Combined 87 passed plus 24 subtests in 4.60 s, including seven prior test files and the three corpus files whose blobs all match the exact cumulative parent. Previously exposed English/Greek corpora and exact output digests unchanged; no fresh holdout claimed. The two new controlled SQLite tests preserve the recovered final passage across backup, deletion and restore (archived library.py blob 4abfb830b020d2de3c81bfb78f7480138370e9a1 and library_backup.py blob e3bec7cfb20b5fcc6e5439501119f9fa130e1619, not exact cumulative versions).

Seven retained real English recognition records (545 segments) from docs/asr-zero-noise-2026-11-26/raw/records, docs/asr-vad-off-2026-11-26/raw/records, docs/live-source-diagnosis-7a53991-2026-11-28/original-artifact/records and docs/hosted-d62df26-complete-2026-11-28/live-sources/records have exactly equal parent/candidate highlight results, each validated against source. Excluded nonspeech controls from this particular parity count. These are retained ASR results, not new inference or a quality grade.

Reproduce: python -m pytest -q tests/test_highlight_final_cue_capacity.py tests/test_source_highlights.py tests/test_highlights_context_memory.py tests/test_highlight_closing_context.py tests/test_highlight_count_context.py tests/test_highlight_middle_context.py tests/test_highlight_notice_integrity.py tests/test_highlight_priority_rescue.py

Candidate production blob d5bdae1487bcc1bd8c7af865ff0836e92dfe45f2; test blob 226c950f3b1e5d999ebcf9fb5042b7da05be72ef.

Fresh qualification job 160112353523 log retry at 04:20 UTC returned HTTP404 BlobNotFound. Git DNS failed; Faster Whisper, PyAV, CTranslate2 and yt-dlp unavailable locally. No redundant hosted retry, native inference or full cumulative qualification. This checkpoint does not close any gate, change advertised requirements, or alter provider policy or version 0.3.0.
