# Terminal batch view refresh after library mutations — 26 December 2026

Exact cumulative parent 70fe289bf969d570ea195ceb6d860224c2e0bc87, 59 ahead / zero behind draft feature head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Read release gates and continuation comment 8092988913. Keep the active feature branch unchanged; publish on an isolated review branch.

## Reproduction and correction

A restored legacy transcript with a NUL warning was linked to a completed batch. Repairing the transcript in the editor changed the real API's warning count to zero, but the terminal batch view still showed one completed with warnings, the old title and obsolete warning. Terminal batches are not actively polled. Refresh the relevant visible terminal batch and saved history after acknowledged library save, generated output or deletion. Fence asynchronous refreshes by view/request/object identity and display stale-data feedback on failure. Do not select another batch or interrupt active polling. The regression checks repair, title, history, deletion, removal receipt, disabled Open action, and no retry of deliberate removal. Generated-output-triggered refresh is not independently exercised in the new browser test.

## Verification

Recovered candidate source artifact 17728649153: outer ZIP SHA256 25a690b37fc0d68bcd4a869645a1e4ed585d7e182344666dec5aa866ed8247a4; inner ZIP ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc matched the manifest at source commit 4fd493d84dce8eeb241f908f851e5e0c1633604e. Reconstructed exact cumulative app.py 116f5a9c8eedc8b2b44c58eebf7517596b5f1aca, library.py bcfedd926cab246298d6ae49d60abbbb55810073, batch_store.py 0e232ce24844b8968f7a90f3613d2ad37b66c7e4, library_backup.py ea8d58217f00c6980e06e68b5c4b1fbc251a23a4, sources.py 5d0ddc94e8e9ac084b844bdedc123a3af2e47708, source_highlights.py d5bdae1487bcc1bd8c7af865ff0836e92dfe45f2 and parent static/index.html 5fcd9dae7dcb2e5907e220603672804e3a8727b8. Exact restart suite blob 22e6640d8dfc766f3be5a76ccd2cc40bd5157117. Supporting modules remain archival, not a fully reconstructed cumulative tree.

Parent browser regression: 1 failed in 11.78 s, stale warning count after successful repair. Candidate:
```sh
LINKSCRIBE_BROWSER_EXECUTABLE=/usr/bin/chromium PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q tests/test_batch_live_editor_refresh.py tests/test_batch_view_selection.py tests/test_process_restart_workflow.py
```
10 passed in 30.22 s. Separately, both actual process restart tests passed in 10.67 s: real loopback HTTP, Uvicorn processes, SQLite, controlled native recognition/provider/speaker/model boundaries, upload/link/batch workflow, highlights, Greek output search, ZIP export equality after restart, fresh database restore and duplicate handling. Chromium DOM test uses real app HTML and real loopback HTTP responses via Python httpx binding; browser navigation was blocked by administrator (ERR_BLOCKED_BY_ADMINISTRATOR), so direct browser HTTP is not claimed. Seven existing selection tests cover view races. Candidate tested blobs: static/index.html e54bc642d578d6dd1d251eeb6ac6dd2f1a327982, tests/test_batch_live_editor_refresh.py 2dc6d07ab7bb3c7bcb07f528ada4ba2af659f3d3.

## Limitations and next work

Actual hosted job log retrieval for 160112353523 and 159155250522 returns HTTP 404 BlobNotFound; failed cumulative qualification run 51791080374 has no artifacts. Git DNS failed; missing faster-whisper, PyAV, CTranslate2 and yt-dlp prevent fresh native model/provider execution. Broader suite encountered missing native imports and a partial run timed out. No expensive redundant hosted rerun, no gate weakening, no native accuracy or full browser/network qualification claim. Restore native execution and full exact-tree qualification; continue version 0.3.0.
