# ASR short-pause coverage — 2027-01-01

Parent 51e543c233c769b3558db0f3cb61af99ee19c6d1 (review/highlight-conditional-openings-2027-01-01); feature and draft PR #2 head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Read the release gates and latest continuation record; compare reports 207 ahead, zero behind. The restored production source matches Git blob 0f7e9c66d14bd65e163add60947051bc1c73749a.

## Reproduction and change

A constructed 12-second float32 recording contains a sound island from 1 to 4.5 seconds, with a 0.5-second exact digital pause inside it, plus an independent covered island. A cue from 2.375 to 3 seconds overlaps only 125 ms of sound, but the parent credited the entire 625 ms interval and suppressed a possible missing-audio advisory. The candidate counts only the intersected sound-bearing 20 ms frame slices, conservatively crediting the full slice if any sample is nonzero. The existing quarter-second shared tolerance, minimum island and pause lengths, recognition options, text, timestamps, navigation cap and public warning wording remain unchanged. The loop stops once the budget is exceeded. This is advisory, not speech detection or a guarantee of completeness.

## Verification

New tests: parent 6 passed, 5 failed; candidate 11 passed. Combined with two exact-source maintained suites (test_asr_coverage_union.py blob 6b1da4bfede26a4977008a1f4fa2e2f8512ba928 and test_asr_single_isolated_sound.py blob e0b880093993e87a08db2ffe6cd9b416e938caf8):

    python -m pytest -q tests/test_asr_coverage_short_pauses.py tests/test_asr_coverage_union.py tests/test_asr_single_isolated_sound.py --tb=short

39 passed in 0.19 seconds; wall including startup 4.99 seconds; peak RSS 132596 KiB; exit 0. Existing 60 randomized union cases included. Exact tested production blob 2d011c3e9b59216194f4f300a02a780305bb2cff, new regression blob 372eb2ca1ccd03bb24c1478435f76c50b5c0ed61. Tests exercise the actual NumPy advisory on constructed waveforms; do not establish native transcription accuracy, persistence integration or complete-app resource fit. No new corpus was approved.

## Blockers

Direct checkout failed DNS resolution. Local runtime probe: ffmpeg, Torch, NumPy available; Faster Whisper, PyAV, CTranslate2, yt-dlp, transformers and local model cache unavailable. A fresh pip download of faster-whisper returned no matching distribution (no available versions); no access restriction bypass. Exact feature independent QA run 51499765900 has four failed jobs; real upload and language jobs skipped; no artifacts returned. Retried Python 3.11 job log 159155250522: HTTP 404 BlobNotFound at 06:17 UTC. No redundant hosted execution. This isolated cumulative review checkpoint is not a feature integration or release. No gate changed or closed. Version remains 0.3.0.
