# Incomplete terminal batch projection — 2026-12-27

Parent: c84d0e4171ce592cb479d57f36a98356c8c41818; draft PR #2 feature head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Recovered and verified parent app.py (074a267270986027b9eda87af3482932e79790c0) and batch_store.py (0e232ce24844b8968f7a90f3613d2ad37b66c7e4) from the retained 4fd493d source archive (artifact 17728649153) and cumulative deltas.

## Reproduction and correction

A constructed SQLite journal with a completed parent and a queued/working child exposes a contradictory status response. The current browser's verifyBatchStatus rejects done with completed != total. A stale cached completed child can also conceal the contradiction. The actual FastAPI history/detail/ZIP endpoints were exercised with a Greek transcript and both pending states, with and without cached success. Before the fix, four new cases failed and four normal-parent controls passed. Project this inconsistent parent as error in history/detail, retain durable child state, do not offer retry links, and preserve the original journal status in the ZIP report with a new explicit warning. Completed transcripts remain downloadable. No stored row or provider policy is changed.

## Local verification

8/8 focused controls passed; 126 passed across the focused file and test_failed_batch_archive.py, test_batch_archive_render_damage.py, test_batch_archive_snapshot.py, test_batch_parent_state.py, test_batch_live_deletion.py, test_batch_saved_record_recovery.py, test_batch_recovery_regressions.py after restoring exact parent batch_store.py. Candidate app.py Git blob 583b098b2e346c40129f36b6ef533ad435e6ea07; regression file 0f1ad465f85ce18fc6805caada8650d74d2b1559. The surrounding library/backup modules and existing test files are recovered historical versions, not claimed exact at this head. The older archive's separate storage regression run passed 1378, skipped 17; that is historical evidence only. No full-browser qualification or actual new speech inference is claimed.

Fresh feature workflow 51499775348 still has failed platform jobs, with Ubuntu logs returning HTTP 404 BlobNotFound and empty steps. Local direct Git DNS unavailable; PyAV, Faster Whisper and yt-dlp absent. Broader local run stopped on dependency errors. No hosted rerun dispatched. No release criteria weakened or closed; version unchanged.
