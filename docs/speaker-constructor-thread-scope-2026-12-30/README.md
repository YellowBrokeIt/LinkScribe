# CPU thread scope during speaker-model construction — 30 December 2026

Parent bf3d5320a3e4f56919d971d7c409eaedc7635d1d; draft PR #2 head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Read the acceptance table, evidence rules, and continuation #8214848795 before selecting work.

## Reproduced defect

The existing CPU speaker adapter invoked _encoder before setting the configured PyTorch intra-op thread count. Real installed PyTorch 2.10.0+cpu reported four threads during the controlled constructor and two during inference, despite a two-thread speaker configuration. A separate dependency-free control records the same ownership/order defect. Move construction inside the existing thread scope so successful loading and constructor failure both restore the prior setting. No model selection, diarization thresholds, speaker labels, transcript wording or resource acceptance gates changed. This measures the configured intra-op setting, not effective total process threads or actual pretrained model resource consumption.

## Verification

Recovered historical source ZIP from Actions artifact 17728649153; verified inner SHA-256 ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc. Applied existing manifest's three diarization splices and verified exact parent blob 440450ad2f9f49b6381e7ba740309e00b5823b11. Candidate blob ecff2e5cb6ac6eef1739418e52da311e60d9868f and new test blob 7de93be5f4100c5c42baaf57991a0938f0dd086f tested locally.

Four focused tests failed before the correction, including three using the actual local CPU Torch runtime (controlled encoder, real tensor inference calculations, and failure injection). All four passed after correction. The first combined run returned 77 passed / 5 failed: two native PyAV decoder tests failed because av is missing, and three geometry checks used an old rounding expectation. Restored the already-existing exact current test_speaker_turn_coverage.py (blob 4de635110638d43eda09c7a91375892715714d7e), not an altered acceptance criterion. The four other maintained test blobs were independently matched against the parent. Reran the five exact maintained test modules plus the new test, with only the two unavailable native decoder tests explicitly excluded: **80 passed, 2 deselected in 3.71 seconds**.

    python -m pytest -q tests/test_speaker_constructor_threads.py tests/test_free_diarization.py tests/test_speaker_cluster_admission.py tests/test_speaker_evidence_bounds.py tests/test_speaker_window_budget.py tests/test_speaker_turn_coverage.py -k 'not test_decoder_resamples_real_stereo_wav_and_enforces_duration and not test_corrupt_audio_gives_readable_failure'

## Outstanding

Direct Git DNS lookup still fails. Cumulative qualification job 160112353523 log retrieval returned HTTP 404 BlobNotFound on this run. PyAV, faster-whisper, CTranslate2, ONNX Runtime and yt-dlp are unavailable. Local Torch is not the pinned speaker runtime; the controlled encoder does not establish acoustic accuracy, native model loading, whole-machine resource fit, or current application end-to-end execution. No new hosted run, version change, gate closure or release. Continue exact current runtime recovery and actual native workflows.
