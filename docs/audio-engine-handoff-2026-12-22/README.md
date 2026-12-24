# Audio engine handoff — 22 December 2026

Parent: ce04328f6972129e0b259feaf33465c1aa4a715c; draft PR #2. The latest isolated adjacent-pair native [run 51056391281](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/51056391281) finished its compare job with exit 1; the log records a successful 6,553-byte evidence artifact (17544534114, SHA-256 5b7295402d42637bca3b57ee35a5a252500a252756b792d83c34fee1ead5a82b). The detailed result has not been independently recovered in this run; no timing improvement is claimed and no candidate is adopted.

## Production defect

The existing speaker-only workflow explicitly retains its ECAPA encoder and VAD caches while clearing Whisper. The next recognition entry previously decoded the next recording and loaded Whisper without dropping that retained speaker encoder. This creates avoidable cross-job model residency, especially in consecutive uploads/batches. The prior text-AI cleanup does not cover this path. Release the speaker encoder at recognition entry, before decode, with the existing cache-clear and cycle-collection mechanism. Keep VAD and compatible recognizer cache; do not import optional dependencies. Existing cleanup before speaker and text stages remains intact. No model selection, ASR options, data, resource limits or acceptance thresholds changed.

## Local verification

Exact extracted cache-release helper and recognition entry through the model call, with injected decode boundary; real Python lru_cache, weak references and cyclic objects. The new maintained test file runs against full app in repository CI; local run used the extracted subset due to direct Git DNS failure.

- Parent: 1 passed, 4 failed (encoder remained cached and reachable at decode entry).
- Candidate: 5 passed (both timing and retry options, repeated encoder reload after a controlled failure, absent optional backend, unchanged exception identity, VAD/recognizer reuse).
- Local test SHA-256: 5deb42bf8f5465536921a64d3c7dc605b837cf0784c3b2d08e142e277966fdfc.
- Local candidate extracted harness SHA-256: 5253e9640bd31b9727147f3ed17efa571aaa60c5e125236796e0123708010e74.

No fresh speech/model loading or measured native RSS reduction. Native allocator page return, repeated-job resource budget, full app and platform qualification remain unverified. Reloading the speaker encoder for subsequent speaker jobs may increase latency; disk cache is untouched. No release gate closed. Version remains 0.3.0.
