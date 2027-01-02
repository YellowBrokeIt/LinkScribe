# Speaker cache open liveness — 2027-01-02

Parent `cc70694c24d642d449b3ea7cf008431e5006e326`, cumulative review branch `review/asr-repeat-pcm-admission-2027-01-02-149588f` (240 ahead, zero behind unchanged draft PR #2 head `c7d4f84478a0a70a7ed22924048cf0a30544b9f7`). Read the release gates and parent timing feature scan evidence. Recovered archive 149986a from Library and applied the exact compare delta to reconstruct diarization.py (parent blob c1dc6695a701d025aafc20e775f36c6a7ee4d1ea).

## Reproduced defect and correction

A regular cache entry can become a POSIX FIFO between inventory and the blocking open, hanging the worker before its existing identity check. Two real Linux subprocess tests replaced a direct model path and a symlink target with a FIFO with no writer after the real inventory call. Both parent subprocesses reached the two-second timeout (1/3 tests passed; the ordinary-file/symlink digest control passed). The candidate opens in nonblocking mode where available and checks the opened descriptor is still a regular file and has the inventoried identity before reading. Existing bounded hashing, link resolution, byte checks and final inventory checks are unchanged. The earlier fingerprint mutation test now instruments the new opener rather than Path.open; its mutation cases and assertions remain identical.

## Verification

- Focused candidate: 3/3 in 1.77 s. Combined: 59/59 in 6.53 s, exit 0, 8.85 s wall, peak test-process RSS 287608 KiB. Actual POSIX FIFO operations, regular file digests, real Torch tensor operations with a controlled encoder, SciPy clustering, turn coverage and window limits. No pretrained model inference.
- Command: `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 /usr/bin/time -v python -m pytest -q tests/test_speaker_cache_open.py tests/test_speaker_fingerprint_consistency.py tests/test_speaker_loaded_cache_identity.py tests/test_speaker_cluster_admission.py tests/test_speaker_constructor_threads.py tests/test_speaker_turn_coverage.py tests/test_speaker_window_budget.py`
- Candidate blobs independently computed locally: diarization.py a81d8bda5ef1e628fa4c6647cf1f729eed803c15; updated fingerprint regression 6aa7ae1fdf3931d8a50a886de2e7c4cf6cfd338b; new FIFO regression a744edb11b053c2ffb9d66d028a28f2f6b0581ab. Unchanged test blobs matched the parent: ef58c2e1c25a15575cbaae4f24a9fbdea04b83a0, e10cac63a4ac37555c59f8f77459dd307926cccc, 7de93be5f4100c5c42baaf57991a0938f0dd086f, 4de635110638d43eda09c7a91375892715714d7e, 75d35bcb78040c14c8f709eded387d7ce4df7df2.

## Scope and next work

Native speech dependencies (av, faster_whisper, ctranslate2, yt_dlp, onnxruntime) absent. Direct git DNS failure and fresh pip download of av>=11,<17 returned no matching distribution; no local wheel found. Exact feature-head four push workflows still failed; actual Ubuntu log retry 159211952554 returned HTTP404 BlobNotFound at 11:21 UTC. No redundant hosted rerun. POSIX local filesystem liveness correction only, not a general timeout for network filesystems or the third-party model loader, and platforms without O_NONBLOCK retain the ordinary opener. No native Windows/macOS or whole-application verification. No version, model, provider policy or release criterion changes. Next work must verify newer heads and recover native speech/model execution, real integration and independent bilingual meaning.
