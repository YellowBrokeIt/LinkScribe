# Backup chronology admission — 2026-12-04

Parent 7ec7a025305548039a3504bb65042e1ac5ade13b, draft PR #2. The latest exact-head candidate source was recovered from artifact 15791624652 (outer SHA-256 7f128dcf4de05203d21aacd03ca7bc350da05b964c05793bd7a510a5b7fb826b; inner 38e16f1f32ed9aca249fb8d95f9340a9632ec7a4de43e1dd835684e97e6521ed). Manifest commit and original source/test Git blob hashes verified independently.

## Exact parent workflow outcomes

Platform push and PR tests, browser QA 47243485070, candidate archive/install 47243485202, independent Python 3.11/3.13, fresh Linux and actual file upload/exports all passed. Independent language QA 47243485193 failed: translations 6 automatic passes, 4 review, 2 errors; summaries 4/6 structural passes (all four short cases, two long failures). Artifacts 15793952213 and 15793797699 independently downloaded and matched their advertised ZIP SHA-256 values 667d169d0c7e1ece385804616e9d4a1b896b33809539dddb798f6d8209af2db6 and 5ad12d1463beaffcde5040ef09d8d45f3bd01986030ed968698cf5f371e09b8c. Actual long English map 2 again ended "Team se" at 420 characters, after a completed first map. Long Greek failed on the compact note cap. Both retained source records and original exports; no successful summary. Short Greek quotation case finished at 236.748s, close to the 240s limit. Structural pass is not semantic approval. No unchanged experiment repeated.

Actual live-source QA 47243485115 failed. Artifact 15793310723 matched SHA-256 2230e3b548875e7dd14e883555c26f08025391bf6252875981c5a6e32600dd65; source app SHA-256 ec79928ae213f773f6c0e06d2137ad920acad16ca8ef16a4e689f728f88ed1f9 matches local candidate. Dailymotion individual audio, persistence, exports and restart passed, but mixed batch and independent late-dialogue checker failed; 27/28 checks passed, world_changed anchor was absent (saved matching interval text "Yeah"). The raw-to-saved and same complete PCM checks passed: this is a real recognition quality miss, not proof of a timestamp sorting regression. Both YouTube and Vimeo primary acquisitions and two follow-up acquisitions failed. No access restriction bypass, no weakened checker. Silence and generated nonzero-noise tests passed. Do not equate any previous live success with this exact head.

## Production change

Previous source-admission correction rejects backwards native starts. However both v1 and v2 backup validation accepted a source with backwards starts when every interval and its corresponding translation were individually valid, despite highlights requiring chronological source. Reproduced on the parent with four atomic restore cases and one actual FastAPI export response (200 rather than 409). Enforce nondecreasing start times in the shared backup timed-enhancement validation before database writes. Equal starts, overlaps, sub-millisecond intervals, exact source words and matching translations remain unchanged. No sorting or inferred timestamps. Existing inconsistent library rows are not mutated; the browser backup returns the established 409 with explicit SQLite backup fallback rather than silently skipping or offering an inconsistent archive. This may block browser backup or restore of historically unordered records; the raw SQLite preservation procedure is still available. No format version or acceptance criterion changed.

## Local verification

Parent focused suite with new regressions: 5 failed, 20 passed (the two new valid overlap/native precision cases passed). Candidate selected suite: 356 passed, 24 subtests in 9.62 seconds. Command:

    python -m pytest -q tests/test_backup*.py tests/test_streamed_backup.py tests/test_restore_upload_stream.py tests/test_restored_library_edits.py tests/test_timed_source_order.py tests/test_highlight*.py tests/test_source_highlights.py tests/test_library*.py tests/test_batch*.py tests/test_subtitle_literal_text.py tests/test_export_selection.py tests/test_deleted_job_cache.py

Compileall passed. Seven new parametrized cases exercise rejection before any DB access (both versions, with/without optional enhancements), existing row preservation and API conflict, valid overlap/equal-start/native precision through restore, highlight selection, re-export and second restore. Tested Git blob hashes: library_backup.py f5170a49db515f71bdc392e78363d9a9ff01815a; tests/test_backup_temporal_alignment.py 160c07ea35628f04a01512673eb18b9cef90fe75. No fresh model inference or full local suite claim. Exact-head automatic workflows may follow; do not dispatch duplicates.

## Next work

Discover current maintained head; inspect actual model and provider evidence. Explore a materially different bounded language strategy rather than replaying failed truncated-note experiments unchanged; independently verify full semantic coverage and real recognition/timing, provider, speaker and whole-machine resource gates. No v1.0 gate closed; version stays 0.3.0.
