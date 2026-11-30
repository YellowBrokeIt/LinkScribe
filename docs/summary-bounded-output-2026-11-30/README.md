# Bounded intermediate summaries — 30 November 2026

Parent: `c4f68cb5af4ee7b6d4c6743d7074d1506ef5a4dc` on `feature/linkscribe-v03-reliability`, draft PR #2. Version remains 0.3.0.

## Exact-head failure reproduced

The exact-head run [46362631001](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46362631001) passed its cross-platform structural matrix, fresh Linux installation and real file-upload/Whisper/SQLite/export integration. The independent Ollama job was cancelled at its 35-minute workflow timeout; it is not a pass.

The retained artifact is [15352777531](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46362631001/artifacts/15352777531), SHA-256 `b1289b3c3a69d2818929e982e48fc6e3d3c211af129e2eb943ccaf923543ccbc`.

The twelve-case translation corpus completed in 459.8 seconds: 6 automatic passes, 3 review flags and 3 errors. Semantic quality remains unreviewed. Two material cases were rejected by existing guards: elapsed duration was converted into a future start delay, and `5,000 sats` was changed to `5,00.000 sats`. The two-name case still translated both Ελένη and Έλενα as Elena. These are not accepted outputs.

The six-case summary corpus started after translation. Five cases passed structural checks. The final 20-segment Greek photo-archive case did not finish. Its retained trace shows:
- Seven bounded source-map requests, each returning roughly 441–1,545 generated tokens despite a 700-character instruction.
- Two completed chronological reduction requests returned 1,125 and 866 generated tokens despite a 400-character instruction.
- A third reduction request ended with `RemoteDisconnected`; the subsequent unload request found the local Ollama endpoint unavailable at workflow cancellation.
- The final case took 1,070.9 seconds and the full summary corpus took 1,548.4 seconds. The workflow reached its 35-minute job timeout before the final synthesis and persistence/export checks could complete.

This was not a model-quality pass. The actual Greek map notes also contain grammatical/fluency issues and need independent semantic review.

## Correction prepared

Intermediate map/reduce responses now use an explicit JSON schema with a maximum of 420 characters per notes field (and 120 characters per chapter title). The application independently rejects notes that exceed the character or UTF-8 byte budget; it never truncates them silently.

Only map/reduce requests receive a 384-token generation budget. Direct summaries and final synthesis retain the existing 2,048-token budget. Source request size remains 3,200 UTF-8 bytes; the model, context size, temperature, thread limit, request timeout, chunking, corpus, provider restrictions and release gates are unchanged.

The intent is to stop the model from spending 100–180 seconds generating long intermediate essays that the reducer then has to re-read. The cap is an output-size safeguard, not a claim that 420 characters always preserve every fact. Any overlong or truncated response remains a visible summary failure with the original transcript intact.

## Tests added/updated

- Request-builder tests verify map/reduce JSON schemas and the 384-token budget, while direct/final requests retain 2,048.
- Evaluator phase classification now identifies map/reduce by the actual response schema rather than prompt wording.
- Boundary tests cover bounded Greek notes, multi-round reduction without source-marker loss, non-shrinking output, and exact source immutability.
- No source fixture, expected answer, acceptance threshold or model setting was changed.

Exact-head hosted unit/API, browser, installation, upload and real-model verification are required. The actual Qwen 3 4B run must confirm that the pinned Ollama runtime enforces `maxLength`; a synthetic schema test cannot prove that. The frozen summary outputs still require independent factual and Greek-language review. No v1.0 gate is closed by this candidate.
