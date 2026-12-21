# Pending save result invalidation — 21 December 2026

Exact feature parent 7e4c31d1fc0b8e3497a60c8d2cb8cc2c5051ac91. The previous committed-result checkpoint was independently replayed against its exact parent 07bf265 (2/8) and candidate (8/8), compared as one fast-forward commit/four files, and promoted with expected-head protection. PR #2 confirmed at 7e4c31d1fc0b8e3497a60c8d2cb8cc2c5051ac91, draft; stable 71812b3 unchanged.

## Functional defect

A successful source-changing PUT acknowledges invalidation of stored translations, summary and highlights before the required revision GET. If the read stalls or fails, the editor has recovery messaging but the separate already-visible completed result still advertises 17 old downloads and displays the outdated source/summary/highlights. Reproduced against exact fetched production JS. The fix renders a clearly marked pending preview with five base durable downloads immediately upon the acknowledged source change, only for the matching visible transcript. Derived downloads and displays are removed; the required GET is still made, and a successful retry restores the exact saved snapshot without a second write. Title-only edits preserve output. Unrelated or hidden results are untouched. No API, model, input/timeout, or acceptance changes.

## Verification

Exact fetched production JavaScript in controlled DOM/API runtime, with a deliberately pending GET and subsequent rejection:
- Extended committed-result harness: parent 10/11, candidate 11/11. Source-changing pending read regression fails parent and passes candidate. Five base links retained; stale 12 derived links and old preview removed; retry uses one PUT and two GETs, restores new text.
- Existing saved-job recovery harness 9/9; editor read-deadline harness 7/7. Exact harness functions executed locally; no fresh Chromium or HTTP server or native model execution for this isolated change.
- Maintained browser workflow already runs the extended test; do not start a duplicate full expensive native suite solely for this UI correction.

## Actual independent QA on prior feature 07bf265

Platform 50820674605 completed successfully (Ubuntu/macOS/Windows). Independent QA 50820674667: API Python 3.11/3.13, fresh Linux, real file upload/Whisper/SQLite/exports, ordinary and long Greek summary jobs and combined actual summary structural coverage passed. Translation job 156843726236 failed after all 12 cases: 8 automatic passes, 3 reviews, 1 error. Actual downloaded artifact 17447928126 SHA-256 verified against upload log: 19f6023329f3fffebb87ee8aa28e15ae2babb2dde5e30819ae664fa8bbec38bd. Inspected translation-evaluation.json. The long archive case's final split retry again echoed source and IDs (duplicating the 14/4 June values); existing numeric guard correctly rejected it. Other actual raw replies contain material mistranslations: "local archive" rendered as "επικίνδυνο στοιχείο", charge as "χαρτοφυλάκιος", counting interviews as speaking recordings; do not approve a simple numeric/format fix as semantic quality. This repeats the failure family of already rejected translation approaches. No new native inference or full semantic approval. Direct Git DNS failed; Ollama unavailable locally. Provider restrictions, wider speech/speaker quality and whole-system resource gates remain open.

## Test evidence

parent: 10/11
PASS save uses the committed record without another GET
PASS highlights uses the committed record without another GET
PASS summary uses the committed record without another GET
PASS en uses the committed record without another GET
PASS el uses the committed record without another GET
PASS source-changing save clears invalidated result outputs
PASS hidden result stays hidden when highlights complete
PASS another visible transcript is not refreshed
FAIL source-changing acknowledgement clears stale visible output while refresh is stalled and after failure: stale source or enhancements remained during the revision GET
PASS title-only acknowledgement preserves existing result during a failed revision read
PASS source-changing acknowledgement does not clear another transcript

candidate: 11/11
PASS save uses the committed record without another GET
PASS highlights uses the committed record without another GET
PASS summary uses the committed record without another GET
PASS en uses the committed record without another GET
PASS el uses the committed record without another GET
PASS source-changing save clears invalidated result outputs
PASS hidden result stays hidden when highlights complete
PASS another visible transcript is not refreshed
PASS source-changing acknowledgement clears stale visible output while refresh is stalled and after failure
PASS title-only acknowledgement preserves existing result during a failed revision read
PASS source-changing acknowledgement does not clear another transcript

recovery: 9/9
PASS normal live result uses its durable saved download root
PASS unbound or foreign library identity does not change the download root
PASS expired completed job recovers exact library row
PASS unknown job and missing library remain uncertain
PASS wrong library identity never displayed
PASS temporary fallback outage is retried using existing policy
PASS superseded lookup cannot clear another receipt
PASS non-404 live failure does not read library
PASS recovered preview is bounded

deadline: 7/7
PASS headers stall opening editor
PASS body stall opening editor
PASS stale reopen followed by stalled refresh
PASS headers stall after confirmed save; retry GET only
PASS body stall after confirmed save; retry GET only
PASS successful save unchanged
PASS successful open unchanged

No release or version change.
