# Explicit correction context — 2026-12-27

Parent: 769b38b325f02cb316a8ddc60bc44b0815512706; draft PR #2 feature head c7d4f84478a0a70a7ed22924048cf0a30544b9f7.

Recovered source artifact 17728649153, inner archive SHA-256 ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc (4fd493d); applied only the GitHub compare patch for source_highlights.py and verified parent blob d5bdae1487bcc1bd8c7af865ff0836e92dfe45f2. All seven existing test-file blob IDs used in the combined run match the exact parent tree.

## Reproduction and correction

Five constructed English/Greek correction openings could select the correction plus routine following material while omitting the claim it corrected, even when both fit the selection budget. A split English correction opening also failed the mandatory grouping check. The candidate recognizes narrowly scoped explicit first-person self-corrections in the existing bounded dependency heuristic (including Greek colon-marked phrases), without grouping ordinary editing statements. Original text, timing, speaker bindings, source fingerprint and selection limits are unchanged.

Parent: 4 passed, 6 failed. Candidate: 10/10 focused; combined 91 passed, 24 subtests passed (3.55 seconds), including existing long Greek archive, deterministic selection, budget, notice, priority and context controls. Command: python -m pytest -q tests/test_highlight_explicit_correction.py tests/test_source_highlights.py tests/test_highlight_closing_context.py tests/test_highlight_count_context.py tests/test_highlight_middle_context.py tests/test_highlight_notice_integrity.py tests/test_highlight_priority_rescue.py tests/test_highlights_context_memory.py --tb=short.

Tested production blob a189f1374aec42d5f0f959628e13960835aea84e and test blob fbba351101a63e3d48de1e5f61d551a0bd8e2d1f. New fixtures are constructed, not fresh ASR or frozen corpus approval. This is a narrow discourse heuristic, not general semantic understanding.

Fresh PR workflow 51499775348 has three failed platform jobs, empty steps; Ubuntu job 159155279324 log retrieval returned HTTP 404 BlobNotFound. Direct Git DNS unavailable and local av, faster_whisper and yt_dlp absent. No new hosted rerun, native speech inference or full current application qualification. No release criteria weakened or closed; version unchanged.
