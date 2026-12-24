# Preserve admitted source evidence in the displayed English summary — 10 December 2026

Exact parent: `28d36956a810b79e5cc8a80fe642287463feefa2`. Version 0.3.0; no release gate weakened or closed.

## Actual evaluation

[Independent QA run 48628364894](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48628364894) passed independent API suites, fresh Linux install, actual upload and translation execution, but failed actual summary (3/6 structural passes; all Greek cases failed). Exact-parent platform, Chromium and source-archive workflows also succeeded. Greek direct responses were oversized; long Greek failed bounded reduction after 890.874 seconds and 20 inference requests.

The actual long English synthesis had a 3199-byte request including the earlier timestamped volunteer count contrast. Its final response nevertheless omitted both counts. It passed the earlier structural evaluator. This demonstrates that merely including source evidence does not guarantee its appearance in the saved result.

Summary artifact 16449882435, ZIP SHA256 `85d19fc4510fe42534df1019744ad085b07c3eef37f571caca035773ca514abb`, evaluation SHA256 `e35d9cd3af16ff6b00f9af161dc09f78e2a29733286c6006e06d8b7b86e25afd`. Candidate source artifact 16445636329, inner ZIP SHA256 `65bab9b78a3798ec7f2720d6cec71bcc173fc074bea5affb63345ba689597b6c`. Exact parent manifest and all seven QA source hashes verified locally.

## Production implementation

When the existing narrow source-binding helper admits a complete earlier count contrast into synthesis, retain that exact source excerpt in the saved summary as a separately labelled verbatim paragraph if the generated prose does not already contain the complete sentence. Preserve original timestamp and speaker annotation. Do not edit the generated prose, replace key points, infer identity, truncate text, change transcript data, or generate another model request. The existing 12,000-character output maximum still applies; an oversized combined result is rejected. This is supplementary source evidence, not an assertion that the generated summary is semantically correct. Existing no-match, ambiguity, quotation, split-segment and request-budget restrictions remain.

Independent evaluator checks the exact source binding through the existing synthesis reconstruction and separately requires the final persisted prose plus the expected source excerpt, rejecting deletion, alteration or attribution drift.

## Verification

Replayed all 12 captured transport events (8 inference, 4 unload/control), exact payloads and timeouts, against the new source using the actual parent artifact. Every request matched; the transcript, generated summary prose, key points and chapter list remained unchanged. The saved summary now ends with:

> Earlier source excerpt (verbatim): [270.5s] [speaker="Speaker 2"] Celeste had received six definite offers and four expressions of interest.

The independent candidate projection evaluator rejects the original unaugmented capture and accepts the replayed projection. No fresh model inference was performed or claimed.

17 focused tests pass (10/17 on original production source, 17/17 candidate); 615 selected summary and Greek regression tests pass. Tests cover the actual captured final response, unchanged direct projection when source text is already present, no truncation, source binding, escaped speaker labels, missing/changed excerpt, changed model prose, actual SQLite save/read, JSON/Markdown/ZIP exports, validated backup and restore to a fresh SQLite file, and exact post-restore export equality. The transport replay and persisted regression exercise the same production functions, not a live HTTP/browser session. The three code blobs match the locally tested bytes.

## Limitations and next work

This is narrow source-evidence retention for the already-supported count-contrast pattern. It does not repair other omissions or contradictions in model prose. A paraphrase may cause the source excerpt to be repeated, intentionally labelled as evidence. If the original excerpt cannot fit the synthesis request, this path is not used. No new quality pass on the frozen corpus, no fresh model inference, no claim of general semantic validation. Greek generation, translation meaning, broader speech recognition, provider access and whole-machine resource verification remain open. No release criteria changed.
