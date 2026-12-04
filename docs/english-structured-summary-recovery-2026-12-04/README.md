# Structured English intermediate fact recovery — 2026-12-04

Parent 09ada3450f8b4a0546f43bc909aaaae250d84c5d, draft PR #2. Exact parent archive workflow 47315330892 artifact 15831371761, outer SHA-256 0fe42e5b5b41e39bc05d8ec146ff869937cbf0aebb9e5d99ccaf0e265ea3b7a6, inner SHA-256 8b676a1ede130289a9fd85a28eba93d8c6b271479cde94f4031857a5de2f50be; manifest names exact parent. Direct git failed DNS; recovered and verified source archive.

## Actual parent result

Platform push/PR (47315330944/47315344043), browser (47315330966), candidate archive (47315330892), independent QA (47315330896) Python 3.11/3.13, fresh Linux install and real upload/Whisper/SQLite/export jobs passed. Both actual language jobs failed. Summary artifact 15831736426 SHA-256 fa8cab32bc756e1376b281faa0076a8383eab1fca63d43e939840b570a803dc8; extracted report SHA-256 416aff64dd98ab26b021d63c9d274db7ee948ac38993db07ebe9243f1d61f6bd. Four short structural passes; long English failed after 18.264 seconds and long Greek after 426.881 seconds. English first map received 1,686 source UTF-8 bytes and returned a 420-character note ending "None of the tasks," despite normal stop. Its incomplete text correctly never reached synthesis. Greek still failed the first compact reduction. Translation artifact 15831169450 SHA-256 09e3990ef59e732bc569e42e0ac1c7dabb670572ef18d2f50c91efd8511e3e45: 7 automatic passes, 4 review, 1 error; long English archive still rejected by numeric guard. No semantic approval.

## Candidate

Instead of repeating the same single prose-note protocol, a known-English long-summary intermediate that actually fails the existing unfinished-420-character guard gets one alternate request for up to three distinct complete facts, each at most 138 characters. Same input, model, 384-token generation, 240-second per-request timeout, source chunking, final schema and existing 3,200-byte request cap. Continue the alternate shape on later intermediates, not repeated retries. The failed response is discarded; validated facts are joined in order (at most 416 characters), with original chapter starts. Reject wrong cardinality, duplicate, malformed Unicode, unfinished or overlong facts, invalid title and existing placeholders. Greek and direct summaries unchanged. The independent observer only collapses a verified unfinished regular attempt when the immediate retry has exactly the expected new format and system prompt with unchanged other fields; it independently validates subsequent notes and reconstructs source coverage and synthesis. No gate/threshold changed.

## Verification

Focused regression suite 38 passed. Selected all maintained summary/translation modules plus color lexicon: 855 passed in 4.05 seconds. Actual retained first English note and canonical request SHA-256 0df696d1eb26911fe82c7efb924cede7b74f653e756ac8139a184e2698590e36 reproduced exactly at the real transport builder with Qwen3:4b four-thread settings. Synthetic responses only after that first reply; all source characters reached the appropriate map, original chapter starts preserved, independent synthesis replay passed, invalid retry/source/model/budget/prompt/duplicate/partial/mutated synthesis rejected. A repeated old capped reply still fails closed, after exactly two requests. No fresh model inference. New schema may still truncate, omit facts or change meaning; one extra inference adds latency and structured three-fact limit may lose nuance. No new resource-fit approval.

Full local collection blocked by missing yt_dlp; broader run excluding that file had failures and timed out, first isolated failure confirmed missing faster_whisper in upstream timing test (66 passed before failure). No full-suite pass claimed. No manual duplicate hosted dispatch.

Verified tested blobs:
- enhancements.py d6ee9172a134b8a2fbec87722ddcc79b22dbcfe0
- tests/evaluate_summary_quality.py 62160f091067084f283ff8c45331a7a97a10ca30
- tests/test_summary_regular_note_completion.py 9ba876a2ec6f3fb53d70cb4c1dc779d58a14b934
- tests/test_english_summary_fact_recovery.py 05e4c7c7d4537a5b2b46630938a5c9158084939c

Version remains 0.3.0. No gate closed or weakened. Exact candidate inference, semantic review, Greek reduction, permitted live sources and whole-machine resource verification remain necessary.
