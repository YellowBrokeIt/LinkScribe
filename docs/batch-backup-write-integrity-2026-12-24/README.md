# Batch and backup archive write integrity — 24 December 2026

Parent: cd457d39a13b6763c495f8d22598dc2e3c681490. Draft PR #2 head checked at c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Prior continuation: #8029720542. The isolated parent is nine commits ahead and zero behind the draft.

Python ZIP writes can return fewer bytes than requested without raising. Both batch archive generation and the browser backup writer previously passed the unchecked destination to ZipFile. Real files with controlled short/zero writes at nonempty write calls 1, 2, 5 and 10 reproduced silent success. These are fault injections, not evidence of a real production disk outage.

The batch writer uses the already tested _CheckedExportWriter. The backup module uses its own small checked delegating writer to avoid a circular import or new packaged dependency. OSError propagates, so the existing HTTP routes close their owned temporary streams instead of serving them. No change to archive members, manifests, restore limits, provider policies, or validation rules.

## Verification

Local Python pytest: parent **2 passed / 16 failed (0.24 s)**, all failures DID NOT RAISE OSError; candidate **18 passed (0.11 s)**. Real files, stdlib ZIP and a real SQLite file; batch snapshot/render and backup row validation boundaries controlled. Normal batch ZIP CRC, member text, failure report and warnings; normal backup ZIP CRC, JSON and SHA256 manifest; SQLite connection closure and unchanged row after failed backup verified. Extracted complete production functions and wrappers were compared by Git blob hash against the repository and candidate; test blob ae2aa6252e1e7331b7dc8dcb9370e1027becd6be. This is not a full app HTTP, restore, restart or live media run.

Direct git access failed DNS; PyAV, faster-whisper, yt-dlp and youtube-transcript-api unavailable locally. Four exact draft-head push workflows (51499765913, 51499765877, 51499765900, 51499765927) remain failed. GitHub public status reports Actions operational on 24 December; that does not establish repository runner recovery. No redundant hosted retry.

No release gate weakened or closed; version remains 0.3.0. Full native speech, provider access, semantic quality, speaker recognition, whole-machine resources and exact-candidate integrated verification remain outstanding.
