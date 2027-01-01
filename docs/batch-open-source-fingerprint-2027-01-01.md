# Batch navigation source binding — 2027-01-01

Parent 99585813409f64fe9375dd64fc36d9e2b25eb85c; draft PR #2 head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Read V1-RELEASE-GATES and live-result-source-fingerprint evidence.

A batch report retained in the browser could open a different library recording if a restore or independent database change reused its row ID after the report was fetched. Both ordinary Open and audio-review context used only the ID. Batch status now supplies the original journal source SHA-256 for linked items; both browser actions propagate it through the already conditional library GET, including its retry. Optional field validation preserves compatibility with old responses. The replacement remains accessible through the independent library, and refreshed batch status removes the mismatched link.

Real HTTP process, SQLite, Chromium DOM via explicit HTTP bridge: new regressions 0/2 parent (both stale clicks failed to show rejection), 2/2 candidate in 19.73s (23.60s wall, 152444 KiB peak test-process RSS). Actual process restart before rendering the batch; both normal opens and stale-source rejection exercised. The source replacement is simulated by independent SQL update, not a backup import. Separate existing process-restart workflow 2/2 in 11.86s (upload/link/batch, exports, restore). A broader combined invocation was interrupted after three progress dots; not counted.

Commands:
- LINKSCRIBE_BROWSER_EXECUTABLE=/usr/bin/chromium python -m pytest -q tests/test_batch_open_source_fingerprint.py --tb=short
- python -m pytest -q tests/test_process_restart_workflow.py --tb=short

Source recovery: archive 149986a900eb08ef6ac1b7480ac434b1ad2a2a45 SHA-256 0d26b2b12bf9f63b8dfcd1b31896458c3d1a7721dad730813aaa78feae9982a0. Exact parent blobs verified for app.py, batch_store.py, library.py, library_backup.py, source_highlights.py, sources.py and static/index.html; remaining files from archive, not an exact full tree. Candidate tested blobs app.py f77c281f92c294111afa9dd3cb684083b7faf029, static/index.html d1ee7950344cb61a00f4737427d91f32595bbda6, tests/test_batch_open_source_fingerprint.py d90f9ae1054faa8051087e1accefe06036a81c28.

Limitations: controlled provider/model fixtures, browser fetch bridge and session storage; not native browser network certification or model accuracy. Source string identity, not same-source generation identity. Already-open editor mutation and downloads, historical legacy browser responses without fingerprint, and independently fetched batch warnings are not hardened here. Native dependency retrieval again failed; hosted job 159211952554 log retrieval returned HTTP 404 BlobNotFound. Version 0.3.0; no gate weakened or closed. Keep draft and stable unchanged pending integrated qualification.
