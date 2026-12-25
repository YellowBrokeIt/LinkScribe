# 2026-12-25 — real process restart and legacy restore warning

Continuation of fb4547b1efa0194c49766ca0170fafc3b0ec8b6c (29 commits ahead of draft PR #2). Read the current release gates and continuation #8058423454 before work. Draft head c7d4f84478a0a70a7ed22924048cf0a30544b9f7.

Recovered source artifact 17728649153 for 4fd493d84dce8eeb241f908f851e5e0c1633604e; nested archive SHA-256 ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc matched its manifest. Compared archive commit to cumulative parent; reconstructed all seven changed production modules and verified their Git blob IDs against the parent. Other production files from the archive were unchanged in the comparison. The archived test suite is not the complete latest test tree.

## Change and verification
Added tests/test_process_restart_workflow.py. Actual Uvicorn processes, sockets, multipart WAV upload, workers, link/batch routes, SQLite, source highlights, editable/searchable library, chapters, English/Greek target exports, ZIP downloads, failure journal and transcript backup/restore. Checked three distinct server processes, unchanged transcript records and identical ZIP member bytes after restart and restore into a fresh database, including repeated-restore deduplication. Backups preserve transcripts rather than batch journals as documented. Provider, duration admission, recognition, speaker inference and language model responses are explicitly controlled; silent owned WAV fixture does not establish ASR quality.

The second process test exposed a real inconsistency: admitted old v1 backup with literal NUL in unedited source text exported TXT/JSON but SRT returned 422 and ZIP contained an explanation while library and batch status omitted the warning. Derive current warning for all admitted source segments (not just edited ones); batch reader prefilters source candidates within its SQLite snapshot. No stored text, history or metadata capacity is changed. Correcting source text restores subtitles and clears the notice.

- Reconstructed exact parent production: selected archived integration tests, 246 passed, 8 skipped in 22.18s.
- New process suite on parent: 1 passed, 1 failed in 11.77s (missing legacy warning).
- Candidate process tests plus archived batch warning/storage/damage, backup and editing regressions: 85 passed in 14.50s.
- Tested changed production blob 755705fc0311ac33bf13e3ab76884484dee593ce; test blob 22e6640d8dfc766f3be5a76ccd2cc40bd5157117.

## Limits and next work
Native dependencies absent locally (PyAV, faster_whisper, yt_dlp, onnxruntime), direct git DNS failed. Actual Chromium loopback navigation blocked by administrator; no bypass. Hosted job 159211952554 log retrieval still HTTP 404 BlobNotFound, job step arrays empty. No redundant expensive hosted dispatch. Source scanning overhead for large libraries not yet measured. Exact current test tree, native quality, live providers, browser interactions, packaged installation and whole-machine resource qualification remain open. No acceptance gate or version change. Keep checkpoint on cumulative review branch pending broader integration; no overwrite of active draft or master.
