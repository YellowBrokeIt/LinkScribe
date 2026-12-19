# Greek compact reduction: soft target and timestamp semantics — 3 December 2026

## Exact parent and actual observed results

Parent b4783de7cdb5d38e1e98e997c2443fb74450416a, draft PR #2. The [PR platform workflow](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47003066756), [push platform workflow](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47003059621), [browser](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47003059616) and [candidate installation](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47003059617) completed successfully. [Independent QA 47003059670](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47003059670) passed Python 3.11/3.13 API/regressions, fresh Linux installation and real upload/PyAV/Whisper/SQLite/export integration. Translation job 143901231839 completed all 12 cases (8 automatic passes, 4 reviews, zero errors/fails); summary job 143901231796 failed, 5/6 structural passes. Automatic or structural passes are not semantic approvals.

Downloaded raw summary artifact 15670914394, SHA-256 121586b910fac596b16075859bf87ddc945e17b4f2240798d09125b04e964c3e; extracted evaluation SHA-256 53f9146febea935038a5ea0bdc62bc5142c75499962be006b1d4c0338b4ae379. Translation artifact 15671576679, SHA-256 9bec99ded9338206b52a65b828b9348e30836faa810ba605be8eb7f9ab5c8ac2; extracted evaluation SHA-256 4d2c547570f7d3368c26daa74196832b4cf49422e5454d8dbe4b1af8318d9966. Candidate source artifact 15668839708, SHA-256 11b59c858f508e31c58ef8722ff01a811c8c4a6d2e115e0a62984da817e78a5d, manifest-bound source archive SHA-256 9aca7f59fd55483b527b2ddefe9609cccd7ace6341256f31aaac473646e5e263. Direct Git checkout still fails DNS; recovered parent production, evaluator, targeted test and release-gate blobs independently match GitHub.

Long Greek summary failed in 449.331 seconds, now reaching the targeted 909-byte second reduction. The first map explicitly exhausted its generation limit; the bounded compact retry succeeded. The protected 1,599-byte original quotation context survived. The first ordinary reduction (1,147 bytes) returned a complete note, but the next response used all 220 characters and stopped without a sentence ending. It unnecessarily restated recording offsets as events ("Στις 540.5s", "Στις 630.5s") and omitted three pending volunteer responses. The existing guard rejected it; SQLite, source text and transcript exports survived. Do not equate this controlled execution with successful Greek summarization.

## Candidate

The second reduction's input consists of three whole selected notes (376, 324, 205 UTF-8 bytes plus separators). After the first reduction there are 3,530 bytes of chronological notes, 330 bytes over the unchanged 3,200-byte synthesis cap. The planner used 440 bytes (220 Greek characters) as an output estimate even though the compact prompt asks for about 150 characters. Use a soft 300-byte estimate instead. The exact observed input becomes 702 bytes (two whole notes), leaving the third note and both later decision notes unaltered. Actual byte accounting, 12-round/progress checks, maximum generation length, 220-character cap, 3,200-byte request cap, existing single retry and truncation checks are unchanged. Output greater than the estimate can require further reduction or failure; this is not a new output allowance. The compact reducer prompt also distinguishes technical recording offsets from actual event dates/times, while explicitly retaining real dates, times and speaker attribution. Source input offsets, map prompts and authentic chapter starts remain unchanged. The independent request accountant checks the revised prompt and whole-note prefix.

## Local verification

- Updated focused regression at exact parent: 0/2 passed (actual 220-character truncated reply reproduced and previous prefix sizing assertion failed). Candidate: 2/2; expanded targeted/Greek/evaluator suite 42 passed.
- Selected summary, translation, financial marker and Marian suites: 693 passed. Full local collection attempted, blocked by missing yt_dlp; no full local integration claim.
- Exact raw transport replay matched all 21 parent events including unloads, payloads and timeouts, and reproduced the actual rejection. Candidate replay matched all 12 actual map inference payloads and replies, including the first failed call. Both reduction system prompts changed; the first response is the retained actual response replayed under the changed prompt (counterfactual, not a fresh result). Second reduction and final synthesis replies were synthetic. Reduction input sizes 1,147 and 702 bytes (previous 1,147 and 909); final synthesis 2,966 bytes in the replay. Independent accounting accepted the complete input sequence, all 11 authentic chapter starts, the whole quotation and the three untouched later notes. No new model execution.
- Tested candidate production blob 7fdd5476ab9f5e1158a208e3bd51562680b85d95; evaluator 2c2619d22f60b6d6a7d10cd0b7549eae95497348; targeted test 6be05a86902b6e2c021fa0418c09e5c2723c6e20.

## Independent inspection of all 12 actual parent translation outputs

The financial marker correction reached a completed translation rather than the prior malformed-marker execution error. The Greek output retains the exact financial values, including the rejected amount, but "Βιτκοιν" and malformed ordinary prose are still quality issues. Observations from the complete existing exposed corpus, not a fresh held-out evaluation:

| Case | Observed meaning or quality |
| --- | --- |
| dev-en-el-transcript-terminology | Major: changes saved to sends and loses denial of saving original audio. Second entry preserves 12 minutes and not-yet-started translation. |
| dev-el-en-people-and-roles | Core roles and negative recipient preserved; Nicholas is used consistently for Nikos, rather than the evaluator's expected transliteration. |
| dev-en-el-bitcoin-amounts | All four numeric values preserved. The separate transfer description is malformed, Bitcoin misspelled, and second sentence malformed. Not approved. |
| dev-el-en-negation-scope | Both negations and undecided sale preserved. |
| dev-en-el-conditional-publication | Major: Giannis becomes Antonios and first approval clause is malformed, although the second segment preserves the deadlines. |
| dev-el-en-uncertain-question | Both alternative counts, question, uncertainty and insufficiency of title preserved. |
| holdout-en-el-quoted-instructions | Quoted imperatives and example distinction retained; adds unsupported transcription-completion context and renders request imprecisely. |
| holdout-el-en-lending-direction | Denial of Bitcoin borrowing, actual book loan and continuing ownership preserved. |
| holdout-en-el-objects-and-times | Major: blue cable becomes green, despite automatic pass; objects, return scope and times otherwise retained. |
| holdout-el-en-literal-example | Quoted command and explanation retained, but exact quoted OK/ENTAXEI answer becomes ACCEPT. |
| long-en-el-community-archive | Major multiple errors despite automatic pass: interviews become letters, Tuesday becomes Wednesday, batteries become πυρομηχανικά, and yellow box becomes red. |
| long-el-en-library-meeting | Major: Thursday becomes Friday, Eleni becomes Elena and Stavros spelling changes; many numbers, loan and final approval condition are preserved. |

No semantic or release approval follows. The repeated errors across different propositions suggest a model-quality limitation in addition to the diagnosed pipeline issue. The next actual language run must be reviewed independently against the original criteria, not merely exit status. Wider acoustic/Greek ASR, provider access and whole-machine/long-recording resource fit remain open. No version, model, provider restriction or acceptance gate changed.
