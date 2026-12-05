# Ordered source timing — 2026-12-04

Maintained parent: 4ffe30c2f0688233a3b05de8b6e8a162c997c30c; draft PR #2. No release criteria or version changes.

## Actual outstanding summary experiment

The isolated English verbatim-map experiment at 06f2442e93ee3467e8f559806ec5713dc37bed23 failed in workflow 47235513526, job 144713447205. Artifact 15787832919 was independently downloaded and matched the logged SHA-256 578d4da70db2f2a261911d921bc9b3e645af49f28edb1e1048b998c199b536ba. In summary-long-en-board-game-day, the second map ended "Team se" at 420 characters; the third ended "personal info" at the same limit. The second truncation exceeded the single-recovery allowance. No summary was saved, no synthesis occurred, and complete request coverage was not achieved. The source transcript, original TXT/JSON/SRT/VTT and ZIP exports, database reopening and fresh-interpreter checks were preserved. Three inference calls, two unloads, case 100.276s, monitor 110.684s, sampled owned-group peak 4,117,176,320 bytes, four CPUs, 6 GiB cap, cleanup complete. The experiment is not adopted; do not repeat it unchanged. No semantic approval.

## Production correction

Both caption and baseline ASR source admission previously validated each finite interval independently without checking chronology. Backwards native starts could be hidden by rounding, and a valid ordered source could become backwards when an extremely short interval retained native precision while its preceding interval rounded up. Downstream highlights could then fail.

Reject genuinely decreasing native starts with a readable error, before saving a transcript; preserve legitimate equal starts and overlaps. If the rounded representation alone inverts order, retain all original bounded intervals. Do not sort text, shift timestamps, alter source words or weaken physical bounds. Captions keep their existing minimum duration. Ordinary rounded output remains unchanged. Sub-millisecond intervals unsupported by subtitle formats still produce the existing explicit export error/ZIP notes.

## Local verification

Direct Git DNS unavailable. Source recovered from exact maintained-head archive artifact 15779928533; outer SHA-256 2bdac9ab80b061b01c08c8ea783b40c6e900aed981cce953e52400e88a6187fa, inner archive SHA-256 24f0f6d75fbc89b2571f658cef31caf57f599ebd90e0b76a76a5630279d04731. Manifest head and parent app.py, caption/ASR admission tests and release-gate blob identities independently matched GitHub.

New regression suite: five failures and four passes on the parent after correcting an initial caption-boundary fixture; expanded candidate suite 12/12 passed. Real FastAPI API/persistence path with controlled recognizer results verifies failure cleanup/no partial saved transcript, valid native precision through upload, highlights, JSON and ZIP exports, explicit SRT rejection, and backup restoration. No new media inference or provider access claim.

Selected local suite: 386 passed and 24 subtests, 11.07s. Command:
    python -m pytest -q tests/test_timed_source_order.py tests/test_asr_admission.py tests/test_caption_admission.py tests/test_source_highlights.py tests/test_highlights_context_memory.py tests/test_highlights_integration.py tests/test_highlight_read_damage.py tests/test_highlight_refresh_race.py tests/test_backup*.py tests/test_streamed_backup.py tests/test_restore_upload_stream.py tests/test_restored_library_edits.py tests/test_library*.py tests/test_batch*.py tests/test_subtitle_literal_text.py tests/test_export_selection.py tests/test_deleted_job_cache.py

Compileall passed. An extended local suite including speech evidence and speaker timing could not complete: 82 passed, 24 subtests, 40 failures due to missing faster_whisper. DNS prevents retrieving that dependency here. Exact-head hosted integration remains required.

Retained actual large-v3 recognizer report docs/large-v3-hosted-results-2026-11-28/artifact/recognizer-report.json (SHA-256 26098ab9a14bc328d7c9aea77e43defadbec57d1055f8190976ecd492fc6485f): replay of eight cases, nine native segments (five Greek and three English cases) matched the parent and expected production intervals exactly, using the retained model responses, not fresh inference. Synthetic 30,000-cue local tracemalloc peaks: parent 7,261,648 bytes, candidate 9,163,840 bytes; times 0.3316s and 0.3187s respectively. This is Python allocation overhead only, not a full-machine memory or real inference resource measurement.

Tested app.py blob e3311b8c14b4e83807c0a21977eb850a67b9f9f9; tests/test_timed_source_order.py blob 195df539e76d65e1a97c3325bf4b1ab20da950b0.

## Continuation

Discover latest maintained head first and inspect exact-head automatic hosted results before claiming integration success. Continue alternative bilingual model/summary quality work rather than re-running unchanged failed isolated experiments. The independent language suite at the parent still has 6/12 automatic translation passes, 4 review, 2 errors; structural summary 3/6. Do not infer semantic accuracy from these counts. Broader actual ASR, providers, speakers and release resource/quality gates remain open.
