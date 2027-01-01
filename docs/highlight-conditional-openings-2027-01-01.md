# Source-highlight conditional openings — 2027-01-01

Parent fdc4192d51f8826ccaad25193550f21a0e4d1046 (review/marian-unicode-boundaries-2027-01-01); feature and draft PR #2 head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Read the release gates and newest cumulative evidence. The exact parent source_highlights.py from the retained runtime overlay matches Git blob a5a9f621600b9730891365d9105b095896e8e58d.

## Reproduced defect and correction

A constructed 25-segment transcript with competing high-priority passages produced a misleading selected approval while omitting its explicit condition. For the English "As long as the inspector signs the certificate." control, the parent selected [0,1,2] and [22,23], excluding condition 3; candidate selected [0,1,2,3] and [22,23], retaining all original text including intervening applause (20,236 vs 20,284 UTF-8 bytes, both below the existing cap). Similar failures occurred for eight English/Greek openings. The existing dependency grouping now recognizes narrow multiword conditional openings, including split openings within the existing raw passage. No change to source words, timestamps, ranking thresholds, limits, public schema, provider policy or acceptance criteria. This is a conservative local heuristic, not general discourse understanding.

## Local verification

New regression suite: exact parent 5 passed / 11 failed; candidate 16 passed. Combined exact-source run (new tests plus prior explicit-correction and punctuation-bridge tests, Git blobs fbba351101a63e3d48de1e5f61d551a0bd8e2d1f and ad8b36cd5b550e0fdbb2fc676263897cd2c7354e):

    python -m pytest -q tests/test_highlight_conditional_openings.py tests/test_highlight_explicit_correction.py tests/test_highlight_punctuation_bridge.py --tb=short

48 passed in 0.69 s; elapsed including startup 2.68 s; peak RSS 129680 KiB; exit 0. Candidate production blob 10faa1ecf31204c01f67bff6c9a5c7733f3fa105 and test blob e0e2bcad174f6361f32265635ca0868015fa7401. An extra nine locally reconstructed middle-context tests passed but the reconstructed test file did not match the repository blob and is excluded from exact-source totals and publication. Existing frozen validation corpora were not run or modified; no new semantic or arbitrary-recording coverage claim.

## Remaining blockers

Direct Git checkout still fails DNS resolution. Local probe found ffmpeg and CPU Torch but no Faster Whisper, PyAV, CTranslate2, yt-dlp or local model cache. No model or provider substitution. Exact feature independent QA run 51499765900 failed; actual Python 3.11 job log retrieval for 159155250522 returned HTTP 404 BlobNotFound at 05:22 UTC. Real upload and language jobs were skipped. No redundant hosted rerun, no native inference or full application qualification claimed. The feature branch and draft PR are preserved, and this delta is a reviewable cumulative candidate, not an integration or release. No gate changed or closed. Version remains 0.3.0.
