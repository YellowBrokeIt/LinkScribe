# Generated enhancement admission — 13 December 2026

Exact parent: 3dce6a982e574e0f93247702c5e895989f431060. Source recovered from candidate artifact 16673832479; inner ZIP SHA-256 3cf0705fa9a202786241777f3bb7b92f634d2223deb2dff6a35729690820f88a matched manifest. Parent app.py blob 29a3fe7383ec0acb3ffd23c51c64f43c6e30e3a6 matched GitHub.

## Reproduction and correction

A successful language adapter return could contain translated timing drift, a missing segment, or a summary chapter outside the source timeline. The worker wrote exports and marked the record done, but the strict backup subsequently failed with BackupInconsistent. Constructed adapter returns (not actual native-model failures) exercised the real application, SQLite and ZIP. Parent focused 1 passed, 6 failed in 0.55s. The valid case is unchanged.

Before assigning generated translation or summary to the record, reuse the existing strict timed-enhancement validator. Reject each bad optional result independently with a durable warning; do not save or export it, and preserve the original source, highlights and other valid enhancement. No old rows are rewritten, no legacy backup validation or language acceptance criteria change. This is a structural defense, not a general semantic/serialization guard or source admission change.

Candidate focused 7/7 in 0.65s. Combined 126 passed in 5.37s:
PYTHONPATH=. python -m pytest -q tests/test_features.py tests/test_model_lifecycle.py tests/test_speaker_chronology.py tests/test_summary_chapter_span.py tests/test_backup_temporal_alignment.py tests/test_backup_chapter_order.py tests/test_highlights_integration.py tests/test_generated_enhancement_admission.py --tb=short

Actual job ZIP, source fidelity, saved warning, SQLite backup and restore to a distinct file tested. No fresh native ASR, translation, summary, browser or whole-machine resource qualification on this candidate. Local native dependencies unavailable (yt_dlp, faster_whisper, av). Tested blobs: app.py 3f02c8962cf0442d6f19600f8bc909d7f9336598; tests/test_generated_enhancement_admission.py b2715dabe6cfe1d83df989199b3e1fa2d1bcec2a.

## Actual exact-parent hosted failure review

[Independent QA 49108987922](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49108987922): real audio upload, fresh Linux installation, API/regressions on Python 3.11 and 3.13, translation job passed; both summary shards and combined summary gate failed. Actual logs and downloaded summary artifacts inspected. Four direct cases passed structurally (including Greek quotation/correction); long English failed after 48.162 s when structured map response introduced ungrounded foreign script (`额外p`), which the existing guard rejected. Long Greek failed after 1204.981 s with a 240-second request timeout; prior reductions include clipped and incomplete content. Original transcripts preserved. Summary artifacts 16674646662 and 16675556290 matched logged ZIP SHA-256 7db14391bb41d6c1188099d6807240660f3be26ee8cb2f1873fb16906e9fc238 and 516c82a93dcd651a54efac5b71a4deb7ed8518ba835f85d0f9ecc702aadb406e. No fresh semantic approval, no retry of the unchanged expensive model task. Candidate corrects the independent persistence-boundary defect, not these model failures.

[Platform 49108987929](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49108987929), [browser 49108987923](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49108987923), [candidate artifact 49108987930](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49108987930) passed at parent. No acceptance gate weakened or closed; version remains 0.3.0.
