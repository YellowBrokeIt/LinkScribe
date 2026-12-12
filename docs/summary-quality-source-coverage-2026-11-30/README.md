# Summary QA speaker-context coverage correction — 30 November 2026

Parent: \`d38c9f0337b29b8080a6f6062ac90ab0ece8bc16\` on \`feature/linkscribe-v03-reliability\`, draft PR #2. Version remains 0.3.0.

## Actual failure reproduced from the exact-head workflow

The exact-head run [46357244552](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46357244552) completed the full frozen six-case summary corpus, then exited nonzero. Its retained artifact is \`15349279869\` (ZIP SHA-256 \`c9d9b44d35b5b21f74576bc1f1f9af5b7b22388ac189cfcb9acd443534eb7fd7\`). The extracted \`summary-evaluation.json\` SHA-256 is \`adb35706adc7058c7a1d2ef492d40e81dacf09c78ef1efef009e7990d0a8e1c2\`.

The job log printed \`structural_pass: false\` for all six cases. Inspection of the actual request/response artifact found a QA-harness mismatch, not lost transcript data:

- Production \`enhancements._summary_prefix()\` renders each source group as \`[timestamp] [speaker=<JSON string>] source text\` when a speaker label exists.
- \`tests/evaluate_summary_quality.py::inspect_case()\` reconstructed the expected prompt as \`[timestamp] source text\`, omitting the speaker annotation.
- The source chunks independently reconstructed every original segment for all six cases, and the actual Ollama user messages contained the speaker annotations. The evaluator nevertheless compared those correct requests with its incomplete expected string and marked the source-coverage check false.

This is why the false result appeared for every case, including the four that returned a summary and passed all other structural checks.

## Correction

The evaluator now has a separate \`expected_source_request()\` renderer that includes the exact timestamp and JSON-encoded speaker label used by the production request, while preserving the original source fragment. \`source_requests_preserve_source()\` requires both indexed lossless reconstruction and equality between the expected and observed source requests. \`inspect_case()\` uses that check.

The new regressions cover:

- Quotes and newline characters in speaker labels, using the production JSON-string representation.
- Multiple fragments from one source segment, with the speaker annotation repeated on each fragment while the original text is reconstructed exactly.
- Rejection of missing source characters.
- Rejection of a dropped speaker annotation.
- Compatibility with unlabelled and whitespace-only labels.

No production summarizer, prompt, model, inference option, chunk budget, timeout, provider policy, source fixture or acceptance threshold changed.

## Verification

The exact retained artifact was replayed offline with the corrected production QA helper; no inference was rerun. Results are in [\`replayed-source-coverage.json\`](replayed-source-coverage.json):

- Four cases now pass every structural check: English consent/roles, Greek workshop counts, English quoted-command and long English board-game day.
- Two Greek cases remain failed. The short Greek quotation/correction case timed out at the existing 240-second request limit. The long Greek photo-archive case timed out on its first map request; seven source groups were planned but only one source request was observed, so the corrected source-coverage check correctly remains false.
- The model's actual summaries remain \`semantic_quality: unreviewed\`. The Greek workshop output has obvious grammatical errors; the English consent summary is nearly a transcript-length restatement rather than a concise summary. The timeouts remain real failures.

Local verification on the exact candidate source archive:

- \`tests/test_summary_quality_evaluator.py\`
- \`tests/test_quality_workflow_contract.py\`
- \`tests/test_summary_prompt_contract.py\`
- \`tests/test_summary_boundaries.py\`
- \`tests/test_summary_placeholder_guard.py\`

**43 tests passed**. The offline replay re-evaluated all six retained request sets: 4 structural passes, 2 structural failures. This is not a new model run or semantic-quality approval.

The exact-head hosted structural matrix, browser QA, fresh installation, candidate archive and actual audio-upload integration had passed on \`d38c9f0\`. The independent real-model workflow failed because of the false source-request check plus the two genuine Greek timeouts. A new exact-head run is required to verify this correction in CI; the frozen summary corpus and all quality gates remain unchanged.

## Remaining summary blockers

The default \`qwen3:4b\` summary output still requires independent factual/fluency review. The Greek morphology failures and Greek request timeouts are not fixed here. This change only makes the source-coverage evidence accurately represent what was actually sent to the model. No v1.0 summary or language gate is closed.
