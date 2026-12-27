# Batch late terminal claim — 2026-12-27

Parent 8ecdb3c3da72aa6af352122f6fa368dcc0a55455; feature head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Read the acceptance gates and prior setup-readiness evidence. The latest durable journal claim can return done after the worker's initial library lookup found no record. The previous worker treated both terminal outcomes as failure, rewrote the successful journal entry as removed, and omitted the still-saved transcript from the batch export.

Factor the existing admitted saved-record read into a shared helper; recheck it for a newly observed terminal success. Preserve unreadable-record errors, actual missing records, terminal failures and removal fences. No provider request for an already completed job. Later items continue; no source/model/acceptance policy change.

Source archive 17728649153 for 4fd493d84dce8eeb241f908f851e5e0c1633604e recovered, inner SHA256 ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc verified. Current app.py parent blob 1e2d234b07e4817dc855afcbff37dbf78ff24bb1. The archived and current original _process_batch block both have 6403 characters, FNV-1a dd24e515; cumulative comparison shows no changes in that function. Tested and staged replacement block both have 6627 characters, FNV-1a 803ca2f0. Exact current batch_store.py reconstructed, Git blob 0e232ce24844b8968f7a90f3613d2ad37b66c7e4. Surrounding app/library/backup modules are archived; full exact-head integration is not claimed.

Focused parent 3/6, candidate 6/6. Failures on parent: terminal done became error, damaged source falsely reported removal, and deletion-after-read fence was not reached. Candidate combined 76/76 in 6.23s with real SQLite, FastAPI HTTP batch detail, ZIP transcript export, Greek content, controlled interleaving and real journal writes. Repeated reads after clearing in-memory state preserve the correct batch result. No live provider acquisition or native inference. Test blob badc13c6665323d034e0fd3666defd3196f7a486. Command:

`python -m pytest -q tests/test_batch_late_terminal_claim.py tests/test_batch_saved_record_recovery.py tests/test_batch_recovery_regressions.py tests/test_batch_ack_identity.py --disable-warnings`

Fresh Ubuntu job 159155279324 log request returned HTTP404 BlobNotFound, no steps. Git DNS failed; PyAV, faster-whisper and yt-dlp not installed locally. No new hosted dispatch or fresh native speech, full browser, language or packaged installation verification. Version 0.3.0; no gate changed or closed.
