# Live provider QA: observe the bounded audio decoder — 10 December 2026

Parent: 5a02aa92fb81884f7fbf1074894112fb9718884e, draft PR #2. Exact parent source archive artifact 16367035843, inner ZIP SHA256 c9fbf12c6651b9a5d54b5087221077013b60314d9ebd0f54d6763936237c8422. Parent executed harness matches archive SHA256 903d0b62e17a2d87845f92f825ca4319c716a85d9c7762082a17fbfb48084409.

## Actual failure diagnosis

[Live QA run 48472292958](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48472292958), jobs 148899270293 and 148899270587. Artifact 16366122969 ZIP SHA256 dbb587084e93a354349c54444c468e57ab495b92f1d5941cb12731fd706eeb1c; provider-report.json SHA256 9e1040850807d36df5ba8bb9ecb802eb5e2d30de479e6e7af0e96e31fa29a54d; events.jsonl SHA256 5aef0e8bd0ad7968ec53b28fe267dd202b10e7914cf5a369fb8c17fc4c3dafb1.

Dailymotion actual acquisition and recognition completed: 734.1453125 seconds, 74 saved segments, job/library exports. The strict acceptance harness then failed "Missing or repeated normal ASR observation." The event log contains a real transcribe request, info and 74 segment constructions, but no audio_decoded event. Digital silence was rejected by the application before inference, yet QA failed "Digital silence must be decoded exactly once." White noise also returned the application's no-spoken-words error after an actual transcribe request, but lacked the decoder observation. Mixed batch and restart were consequently not exercised. These remain failed acceptance checks, not retroactive passes.

The bounded frontend introduced earlier calls app._decode_bounded_audio directly instead of either Faster Whisper decode_audio alias. The old live runner only wraps the latter two aliases. Correct the observer binding, preserve both fallback observers to detect unexpected second decodes, call the original decoder exactly as invoked, and retain the same array identity/PCM hash/shape/sample count/zero checks and optional tail capture. No fake decode events or relaxed assertions. No production code, provider policy, model, fixture, acceptance criterion or runtime resource cap changed.

Five other provider attempts remain real access failures (YouTube sign-in verification; Vimeo login or HTTP401). No workaround or credential use. [Actual browser run 48472293030](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48472293030) passed all 38 checks, including the new source-highlight speaker presentation and real ASR. Exact-parent [independent QA](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48472293047): fresh Linux, Python 3.11/3.13 API, real upload and translation jobs passed; summary failed three Greek cases. Structural translation success is not semantic approval. Parent platform and archive workflows succeeded.

## Local verification

New regression exercises the actual serve() wiring and production _recognize with synthetic native decoder/model boundaries, without network or model inference. Parent 1/3: speech and silence reproduce the exact hosted assertion errors. Candidate 3/3: same full array observed, silence observed before model load, decode failure preserves cause and emits no success event.

Command: PYTHONPATH=.:tests pytest -q tests/test_live_decode_observer_wiring.py tests/test_bounded_audio_decode.py tests/test_asr_admission.py tests/test_asr_timing_bounds.py tests/test_asr_restored_tail_followup.py tests/test_asr_dailymotion_tail_followup.py --disable-warnings

77 passed, 4 skipped (real PyAV parity cases unavailable locally). Source harness SHA256 e3ad2a0e2c0c5d34125ac93e54681c0e126b71364994a2891521dd7b68b4b409; new test SHA256 157fddbb1a028a5613dd8bd0a44cb4f96040e36f1087634547d550942ee3dc05. Fresh hosted execution needed; no reconstructed evidence counted as native recognition, full live source pass or restart pass. The push-scoped existing live workflow will exercise the corrected wiring; no redundant manual dispatch.

Decision: prioritize the actual live/batch QA regression while the generated language quality gate remains unresolved. Version remains 0.3.0; no gate weakened or closed.
