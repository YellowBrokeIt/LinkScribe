# 2026-12-17 — Failed batch recovery and browser contract integration

Base feature commit: 44194ccc3be2ed42ae7c6226f85b4595ccac4f99. Parent browser review checkpoint: 05f25ff9aceccc04a15e5e358eab049f26ad23dc. This change does not alter version, provider access rules, or release gates.

## Evidence and defect

Live provider run https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49899081966 produced a successful individual Dailymotion record but both items failed in the later mixed batch (Dailymotion returned no downloadable formats; YouTube unavailable). Artifact 17045709921 SHA256 fd4f616360dd769897535f6d7a5ea240e3842069673b630592cf26fdc473287a contains the actual durable SQLite journal, report-only archive, and prior successful record. The all-failed batch should not be presented as a successful transcription, and preparing a new batch should not silently include completed or deleted items or reuse permission.

## Implementation

- Batch status exposes ordered canonical failed-source URLs only for complete, bounded, internally consistent terminal journals. Deleted, completed, already-saved, damaged, duplicate and invalid entries are excluded or fail closed. GET does not perform downloads or mutate the journal.
- UI explains zero successful items and report-only ZIP; a separate explicit action prepares a new batch from eligible failed sources. A nonmatching draft requires confirmation. Current options are preserved, consent reset, provider restrictions acknowledged, and no new request is sent until the user submits.
- Browser QA includes the new test alongside the existing browser contract suite. No original transcript or batch history is modified.

## Verification

Recovered exact feature candidate source from artifact 17046547091 (SHA256 c41a9ed4bb29d8757e3cf206415721dbb2319b4b2b267bee1e38ee194fb03a43). Direct Git DNS unavailable; verified source archive and connector publication instead.

```sh
PYTHONPATH=.:tests pytest -q tests/test_batch*.py tests/test_failed_batch_archive.py tests/test_failed_batch_preparation.py tests/test_library_batch_edit_identity.py
# 698 passed, 3 skipped in 26.22s
PYTHONPATH=.:tests LINKSCRIBE_FAILED_BATCH_ARTIFACT=/mnt/data/github-actions-artifact-17045709921.zip LINKSCRIBE_BROWSER_EXECUTABLE=/usr/bin/chromium pytest -q tests/test_failed_batch_preparation.py
# 9 passed in 8.69s
```

Actual failed SQLite journal replay, report ZIP, restart, duplicate/corrupt/removed/already-saved controls, real Chromium confirmation/cancellation, consent reset, distinct manual resubmission with correct sources and options, preserved old database, mobile 390/320 px, and no page errors. Browser uses local ASGI bridge, not full network HTTP or fresh native provider execution. Three skips in broad suite include browser opt-in; the new browser case passed in the second command.

Locally tested SHA256:
- app.py ab35de5ea49c2752237853357feaa952c3608966539678fbece19714b09370a5
- library.py dd0a21e167ad10614eae856e7e3abc3e39c0fedb14e413ad3170bc6375947f5a
- static/index.html dc2ff26a965e6db0d67069d9789b607b3408e36211ef1551acdc06fdb2cb5552
- tests/test_failed_batch_preparation.py 79d07d775c60fe60931e80a7b6a4910753a7dc0f9af1a8073af3c83fc8ac71d8

Browser review checkpoint hosted run https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49909037269 succeeded before integration.

## Rejected native translation experiment

Separate candidate 6b72edfa689abae0a0fe72a8df4a0fe7a4cb193b failed targeted native run https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49909615305. Verified artifact 17049813276 SHA256 6c8fd4d9fe3107584abcb057b30c5452896fb21f725d48090a4bb175da0ac26c. Initial response in 20.607s changed blue cable to green and folder to lens. Greek-containing schema retry returned English and invalid JSON/commentary, exhausting 2048 tokens after 179.638s. No translated output, source preserved. Do not promote or repeat unchanged experiment; different recovery/model route and independent fresh validation needed.

No new provider or native inference success claimed. Late-dialogue, bilingual semantic quality, speaker recognition, provider availability, and whole-machine resource qualification remain open. No v1.0 release.
