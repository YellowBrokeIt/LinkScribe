# Batch archive damaged-record isolation — 2026-12-01

Parent: fbbb92174496c015d6dfb2f84e81f992e3be2ef7. Draft PR #2. No release.

## Exact parent verification and language failures

The [push platform tests](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46719716826), [PR tests](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46719732900), [browser](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46719716955) and [candidate installation](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46719716858) succeeded. [Independent QA](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46719716866) passed Python 3.11/3.13, fresh Linux and actual audio upload; both real Ollama jobs failed. Direct logs 142902214355 and 142902214377 and both downloaded artifact SHA-256 digests were checked.

- Translation artifact 15529535835, SHA-256 c525bd35e876b07e5459256924d8554a1214381de97774abf775bf392c01cdfd: 8 automatic passes, 3 reviews, 1 error. The Bitcoin amount case returned the original unchanged, then the protected recovery request failed HTTP 500 after 32.269 s; the response body was not captured. Do not infer the cause or treat automatic passes as semantic approval.
- Summary artifact 15528896215, SHA-256 0337570ded3ba56284cd8f307f6eb46e6f03b86fda493c7429e8065a91546d4c: 3/6 structural passes. The two short Greek cases timed out at the existing 240 s per-request limit. The long Greek case failed at 560.059 s with the existing possibly-truncated compact-note guard, after 11 total request events. Original transcripts were retained. No semantic or resource approval.
- Exact parent candidate archive artifact 15524857994, SHA-256 e5d69c71a1961d16b7c6258419fbe2da30331e99afab2bde92b6d5bd562e58c7; inner ZIP SHA-256 152e5704e98133485801fb9e516a517f9cbc08a396011a1813aff70c45f51640 matched its manifest.

## Implemented and reproduced

A malformed JSON field in one durable completed batch record previously caused the entire batch download to return HTTP 500, even though the other transcript was healthy. Reproduced through the real download endpoint with two saved Greek SQLite records. Eight cases (four fields: segments, translations, summary and processing metadata, each at either position) failed on unchanged parent code: 8 failed, 3 existing tests passed.

The archive writer now isolates JSON decoding, Unicode decoding and recursion errors when reading an individual completed record. The ZIP report explicitly marks that item's export as error, retains its library ID, states that the saved data was not changed, and includes healthy entries and their warnings. This is an archive-only report; the durable transcription journal is not rewritten. Existing deletion handling, optional-highlight recovery, disk streaming and WAL snapshot remain. Unexpected export/write/database failures are not swallowed. This is not a general repair or validation of all possible structurally invalid stored JSON.

## Verification

Applied the tested change to the hash-verified exact parent source ZIP. Ran:

    python -m pytest -q tests/test_batch_archive_snapshot.py tests/test_batch_live_deletion.py tests/test_batch_recovery_regressions.py tests/test_batch_recovery_rollback.py tests/test_batch_snapshot.py tests/test_batch_submission_failure.py tests/test_backup_download_stream.py tests/test_backup_temporal_alignment.py tests/test_features.py tests/test_highlights_integration.py tests/test_export_selection.py

106 passed (1.94 s). The eight new cases check actual HTTP response and ZIP integrity, explicit per-item failure, preserved healthy Greek text/warning, and exact before/after raw SQLite rows and journal. Existing concurrent edit/deletion and unexpected export-failure connection cleanup remain covered.

Locally tested source Git blob hashes:
- app.py 6b87ee02560c124a0cb1f910ffef058f47cb888a
- tests/test_batch_archive_snapshot.py d99833b8d9bcecafccbee58505bcacc1895ff0eb

This narrow, locally verified batch checkpoint uses skip-ci to avoid repeating costly unrelated hosted inference after the exact parent already ran. Exact-new-head hosted verification remains required before release. Language, ASR, source access, packaged installation and whole-machine/long-recording resource gates remain open. No acceptance gate weakened.
