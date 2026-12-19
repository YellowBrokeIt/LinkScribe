# Elapsed-duration translation recovery — 1 December 2026

Parent: 197ff600e7a5a6daeaecb3700fa5db73a24e8c39. Draft PR #2. Version stays 0.3.0.

## Exact-parent verification and actual failure

- [Platform tests](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46655131296) passed Ubuntu, Windows and macOS. [Browser](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46655131131), [candidate installation](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46655130951), fresh Linux, independent Python 3.11/3.13 API tests and actual upload passed.
- [Independent QA](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46655130959) completed. [Translation job](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46655130959/job/142670097063) failed: 7 automatic passes, 2 review flags, 3 errors (12/12 completed). [Summary job](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46655130959/job/142670097113) passed 6/6 structural checks, including long Greek at 616.056 seconds; semantic quality remains unapproved.
- Actual translation artifact 15493926271 outer SHA-256 a8fed461ccc3f64ccdbb94882d9f4ce6df48e47c6d56a0e0413d5c8083cdb1b4 matched GitHub metadata. Extracted translation-evaluation.json SHA-256 cef61188355606ebaaf19e2f4d4fd6efb4bec5d9cea5189bc4b0997db65e1837. The actual first inference rendered "Transcription took 12 minutes" as "Η απομαγνητοφώνηση ξεκίνησε σε 12 λεπτά." and mistranslated original recording as a car. Existing guard correctly rejected it; no retry was attempted. Actual name marker recovery preserved markers but introduced an English article before a name and was rejected; the amount case copied the English source then returned incomplete English. Neither is resolved here.

## Candidate behavior

The same bounded retry already shared by copy/repetition/reference/name recovery now recognizes explicit elapsed-duration inversion within a whole source segment, supplies target-language duration guidance, and requires the original numeric-unit pair in an explicit elapsed relation before accepting the retry. Existing final segment-level guard remains unchanged and all previous validation still runs. No extra retry budget, model switch, altered source, schema change, threshold weakening or fabricated output. A legitimate same-value future start and split fragments are not recovery triggers. The conservative recognizer does not prove general semantic accuracy or detect every duration paraphrase. A retry can increase latency.

## Local verification

Exact-parent candidate artifact 15490688999 outer SHA-256 06729cfcf5ec4f31897549858c4ec72dafeedccd4b34f7f907f609c82b36d355 matched GitHub metadata; inner source ZIP SHA-256 c97c4fc069a6a897f131b5995cde5becd4f9592975709de1720e2f6a4d6697d9 matched the embedded manifest for the exact parent. Both parent source blobs match GitHub. Screening 23 parseable actual inference replies (including retries) found only the observed elapsed inversion; whole-source matching was used to exclude split/masked entries. Actual first failing reply replayed verbatim; corrected retry is synthetic, not real inference.

- New expanded focused suite on parent: 6 failed, 7 passed; candidate: 13 passed.
- Selected tests/test_translation*.py, tests/test_marian*.py and tests/test_features.py: 464 passed.
- Both changed Python files compiled.
- Tested Git blobs: enhancements.py 646167f6ceb6ef7fe634aff721ee1f1f959e51a0; tests/test_translation_duration_roles.py 665b622991448c9be1a9f4e2a711c3cd97b772ba.

No full local platform or real new model execution is claimed. Exact-head hosted and semantic verification, broader speech/speakers, provider access, long-recording resource limits and packaged installation release gates remain open.
