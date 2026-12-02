# Targeted Greek reduction and diagnostic capture — 2 December 2026 UTC

## Reviewed parent e9d6aff56673f41b6cc4cc9db4a122b73689cdc7

The exact parent [platform tests](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46984761145), [browser](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46984751557) and [candidate installation](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46984751519) completed successfully. [Independent QA 46984751482](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46984751482) passed both Python versions, fresh Linux installation and real audio upload/Whisper/SQLite/exports, but failed both actual language jobs.

Translation job 143836020573: 8 automatic passes, 3 reviews, 1 error, all 12 cases completed. The separate smoke report returned PASS (no failures), not semantic approval. The Bitcoin case initially copied the source, then the existing financial-marker recovery received HTTP 500. The raw evaluation recorded no response body; the server log was not preserved, so the cause of the 500 is unknown. The failure is not fixed or excused. [Artifact 15663478596](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46984751482/artifacts/15663478596), ZIP SHA-256 1a32b0326929044b01347e1306ba97bffd1cd64ea7bb0ddb08cd45c31f47e684.

Summary job 143836020661: 5/6 structural passes (short Greek direct case passed in 190.34 seconds this time; no general timeout or meaning approval). The long Greek case took 701.334 seconds and saved the original transcript but no summary. The earlier protected quotation route worked: 1,599 original UTF-8 bytes retained, first ordinary reduction of 1,147 bytes succeeded. The next 1,523-byte reduction returned exactly 220 characters ending midword, and the unchanged guard rejected it. [Artifact 15664068677](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46984751482/artifacts/15664068677), ZIP SHA-256 370dfc7d637905c5688393fc352f6306932c6c4c629e4ce85809c5baf5d218f9; report SHA-256 d921a69b7c65e541da7b1f2038b83d773130dc6cd1992e13539cc086b030e5d9. No actual output semantic approval.

## Correction

For the narrow already-eligible retained original quote context route, calculate remaining synthesis excess after each reduction; reduce only a whole-note prefix needed to approach the same 3,200-byte cap and leave later notes intact. Two bytes per Greek character times the existing 220-character compact limit is a soft planning estimate, not a new output constraint; actual UTF-8 lengths, the 12-round/progress guards, all validation, decoding, model, original source, chronological order, chapter starts and existing retry allowance remain unchanged. Other summary routes are unchanged. The independent evaluator reconstructs the same permitted prefix from observed note evidence and rejects omission of untouched notes. If the result cannot fit, it still fails explicitly.

The hosted owned-fixture QA workflow now retains up to the final 1 MiB of the local Ollama server log in its existing artifact, including on failure. No new hosted job or model request; no production transcript logging or access change. This may help diagnose future HTTP 500 failures, but does not recover the earlier missing log, and a long log may lose early entries.

## Verification

Direct Git checkout still fails DNS. Recovered exact [source artifact 15661402837](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46984751519/artifacts/15661402837): outer SHA-256 9741d11cf3852a1ded7e09ed0ce5e10090c4f90b55fe137d8d512ea3fbefbc22, manifest-bound inner SHA-256 b626fcd74ec80c7d7da43cf3311aa2dbbbba66e62cb51829cc02c722dcbd797a. Parent source fingerprints match GitHub.

- Exact parent focused regression: 0/2 passed (actual truncated reduction reproduced, helper absent). Candidate 2/2; 706 selected summary/translation/enhancement tests passed. Negative controls reject deletion of either preserved late note; UTF-8 and separator sizing verified. No complete local suite claim.
- Offline full transport replay of the actual long Greek case: all 14 parent inference requests matched exact request objects and reproduced the failure. Candidate matched first 13 requests, then used two **synthetic** responses for new reduction (909 bytes versus 1,523; 40.3% smaller) and final synthesis (2,759 bytes). The final two original selected notes, including corrected date/time and 54 versus 72 photos, survived verbatim, all 11 chapter starts and source immutability passed, and independent accounting passed. No fresh model call, semantic improvement or resource result is claimed.
- Workflow YAML and shell syntax verified; actual shell block passed missing, short and oversized log cases with exact bounded output. Hosted capture is unverified.

Tested blobs:
- enhancements.py: 840d7d00e1f0cf9061f69d3462279e74fa0701cc
- tests/evaluate_summary_quality.py: 989d572431c3f235bd7ada155ff085a1c481d92e
- tests/test_greek_summary_targeted_reduction.py: 5b3d8309613ba69438a983313d8d323d7204dc5f
- .github/workflows/independent-qa.yml: bc32cef9749fe0d62957b388f95a181f4b40bc10

Outstanding: actual candidate model evaluation, independent semantic review, persistent Bitcoin recovery error, broader Greek/English acoustic accuracy, provider access and whole-machine/long-recording resource fit. Version 0.3.0, draft PR #2. No gate changed or closed.
