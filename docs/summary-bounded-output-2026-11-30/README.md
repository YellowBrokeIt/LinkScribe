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


## Exact-head test-harness correction — 30 November 2026

The bounded-output candidate at `3965cc8` was published from the verified `c4f68cb` parent after the previous hosted jobs had completed. Its source-archive build, fresh archive installation, fresh Linux launch and browser QA completed successfully. The cross-platform unit/API matrix failed consistently on three tests; the dependent real-audio and Ollama jobs were skipped. The exact failures are retained in [push run 46370369305](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46370369305), [push matrix 46370369320](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46370369320) and [PR matrix 46370376073](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46370376073).

The logs identify stale test doubles and expectations, not a production exception:

- `test_long_summary_keeps_every_note_during_reduction` and `test_summarize_long_transcript_does_not_ignore_later_sections` classified map/reduce phases by searching for `chapter_title` or `Condense` in prompt prose. The new production request correctly carries phase identity in its structured `response_schema`; the mock therefore returned a final-summary shape to a map request. The mocks now inspect `response_schema.properties`, matching the real request contract. The long-note fixture now emits eight notes of exactly 420 characters, forcing more than one bounded reduction group while remaining within the new per-note contract. All eight source markers must survive.
- `test_actual_direct_and_final_requests_bound_key_points_in_schema` assumed every request used 2,048 output tokens and every intermediate request used the legacy `format: "json"`. The actual candidate intentionally uses 384 tokens plus a bounded JSON schema for map/reduce, while direct/final generation retains 2,048. The test now verifies each stage's actual schema and budget, including the 420-character note limit.
- The overlong-note rejection test now covers the first invalid length (421 characters) as well as a substantially oversized response; no clipping or silent acceptance is introduced.

The exact candidate archive was downloaded from the successful GitHub artifact workflow and extracted locally. On Python 3.13.5, the three affected tests first reproduced the hosted failures (`3 failed, 1 passed`). After the correction, the complete focused summary/feature/robustness set passed: **82 tests passed**; an additional summary evaluator/prompt/placeholder/memory set passed **33 tests**. The full repository suite was not run locally because this container does not have `yt_dlp`; no network dependency installation was attempted.

This correction changes test fixtures and expectations only. The bounded production schema, 384-token intermediate budget, 2,048-token direct/final budget, model, input limits, timeout, corpus and release gates are unchanged. Exact-head cross-platform tests and a fresh real Ollama run are required before the bounded-generation experiment can be accepted. No summary, translation or v1.0 gate is closed by this test correction.


## Exact-head 7dc284b regression and correction — 30 November 2026

The corrected 7dc284b exact-head runs passed candidate source-archive creation and fresh archive installation, fresh Linux startup, and browser QA. The cross-platform unit/API matrix still failed one test on all three operating systems and both independent Python versions: test_long_summary_keeps_every_note_during_reduction expected four chapter starts after its fixture had deliberately been expanded to eight source segments to exercise multiple bounded reduction groups. The production result correctly returned all eight source-derived chapters. Logs: [push run 46396252637](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46396252637), [PR run 46396264740](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46396264740), [independent QA 46396252775](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46396252775).

The assertion is corrected to expect the eight original source starts 0, 10, 20, 30, 40, 50, 60, 70. This is a stale test expectation, not a production chapter defect. The exact candidate archive and the complete local focused suites are being rerun before another hosted checkpoint. The real-audio and Ollama jobs were skipped because the unit/API prerequisite failed; the bounded maxLength behavior and six-case Qwen summary corpus therefore remain unverified. No release gate is closed.

## Manual review of retained pre-boundary summary outputs

The previous actual Qwen 3 4B artifact (run 46362631001, artifact 15352777531; summary-evaluation.json SHA-256 a4d612b088f03e0a971a3cb20bc07bb1ce08d97b6be933686663a237d37117c0) was manually inspected to guide the next prompt work. This review is separate from the evaluator's structural checks:

- The Greek bicycle-workshop summary preserves the broad counts and pending purchase, but contains repeated non-native morphology and agreement errors (for example ποδήλατα ελεγχθήκαν, 2 ποδήλατα ανάγκη καινούρια καλώδια, Προσφορά δεν πληρωθεί). It is not acceptable as polished Greek output.
- The Greek quotation/correction summary begins with Σύνολο 4 κλειδιά while eight key points follow; the summary also uses awkward list fragments rather than natural prose.
- The English consent summary is largely a restatement of the source. Its eight key points stop before Beatrice's final booking/quotation checks, although those actions are present in the full summary.
- The long English board-game summary includes both the provisional East Hall/14 September/36-person proposal and the later West Hall/21 September/28-place plan. The later plan is mentioned, but the key points omit it, so a skim reader can retain the superseded plan.
- The long Greek photo-archive case did not reach final synthesis/persistence before the prior Ollama endpoint disconnected. It is not a successful summary.

These observations make the next quality work clear: natural Greek sentence generation, concise summaries, explicit supersession of earlier proposals by later confirmed decisions, and key-point selection across the entire source rather than first-chunk bias. The 420-character map/reduce cap is not assumed to fix these semantic problems; the new exact-head model output must be reviewed.
