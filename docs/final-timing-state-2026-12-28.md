# Final optional timing state — 2026-12-28

Parent cumulative checkpoint: 6e26aa6d4d2b75f87e7e82e9bf65b9ab25ee1612. Draft PR #2 head c7d4f84478a0a70a7ed22924048cf0a30544b9f7 remains unchanged.

## Reproduced defect and correction

A final-window postpass returning a word end of 2.02 seconds for a two-second recording raised TimingUnavailable before local projection. Earlier valid word timing was discarded although no subsequent window consumes the last state. Reproduce in English and Greek with controlled native interface and real NumPy waveform. Validate sequential state exactly as before when another window consumes it; final word/segment geometry, token equality, alignment path checks and fallback remain enforced by the existing projection. Keep original text and the bad final interval's baseline timing; retain earlier valid timing with partial status and warnings. Early invalid state still fails closed, and valid two-window output remains complete. This is not a new inference-quality claim.

The exact current optional-word-window fixture contradicted the newer reject-clipping rule. Its old assertion expected the optional interval to be clipped and accepted. The replacement explicitly checks that ordinary recognition still clips while optional timing rejects and keeps its baseline; no threshold weakened. The retained actual native-window-overrun fixture still passes its existing hash and assertions.

## Local verification

- Retained archive artifact 17728649153 verified nested SHA256 ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc (archive commit 4fd493d84dce8eeb241f908f851e5e0c1633604e).
- Reconstructed exact current asr_timing.py e945ead0e9a5471623d233a6506195eb90dc474b and diarization.py 440450ad2f9f49b6381e7ba740309e00b5823b11. Current speaker turn fixture 4de635110638d43eda09c7a91375892715714d7e restored; historical surrounding application, with the interval helper unchanged in the fetched current source.
- Parent new regression 4/6 passed (two final state overruns raised); exact current old window fixture and speaker coverage: 26/27 (one stale clamp assertion). Candidate final command: python -m pytest -q tests/test_final_timing_state.py tests/test_optional_word_window.py tests/test_speaker_turn_coverage.py tests/test_speaker_window_budget.py tests/test_speaker_cluster_admission.py tests/test_speaker_evidence_bounds.py tests/test_timing_conflict_frontier.py --tb=short. 65 passed in 2.11s.
- Tested changed blobs: asr_timing.py f1cd2ecf26d0a91217886d155f8bfee91745b127; tests/test_final_timing_state.py fe0a73eaa0ded89217b32dcd8126e4a3cc5d3a8c; tests/test_optional_word_window.py 567e9ce56e3f6f2426553fdd9101f09c871948b1.

## Blockers

Hosted exact draft-head workflows still fail, job steps empty, log request for job 159211952554 returns HTTP404 BlobNotFound. Newest available source artifact is dated Dec 24. Local direct Git remote DNS unavailable; pip dry-run cannot resolve faster-whisper in this environment; PyAV, CTranslate2, faster-whisper, ONNX Runtime not installed. No fresh native speech, provider, language model, browser, complete current application or full package qualification. Version 0.3.0; no acceptance gate changed or closed. Continue native qualification and cumulative source integration.
