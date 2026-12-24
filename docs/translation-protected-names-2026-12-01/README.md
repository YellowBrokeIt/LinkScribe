# Protected Greek distinct-name recovery — 1 December 2026

Parent: fb3006871c0dee07f089956d05eb3e10e4223f06. Draft PR #2. Version stays 0.3.0.

## Exact-parent verification

[Independent QA](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46636083837) completed its split model jobs without cancellation. [Translation job](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46636083837/job/142603346749) failed with 6 automatic passes, 3 review flags, 3 errors (elapsed duration, distinct names, numeric preservation); all 12 cases completed in 904.792 s. [Summary job](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46636083837/job/142603346925) passed 6/6 structural cases in 1032.412 s. Long Greek completed in 610.729 s using 13 inference and 7 control requests, including source excerpt recovery. Structure does not certify meaning: its final summary preserved the confirmed 3 November 17:30 date, 54/72 selection and EUR 215 cap but omitted the 96 received/24 duplicate counts, the 6 refused/12 pending distinction, explicit silence-is-not-consent, and unaccepted estimate/payment status. No semantic approval or resource-gate closure. Windows/Ubuntu/macOS, browser, candidate source installation, independent Python, fresh Linux and actual audio upload jobs all passed.

Downloaded artifacts matched the SHA-256 values in their actual upload logs:
- translation 15484291396: 3c1c85d18fc5515e654d2f55a39193df987d6952e1f8c35703b88a7407b7487b
- summary 15482592662: 527bb52d804784e3d5b3280406f3ae85b98dd3e5fb184b25027add370748c020
- extracted translation-evaluation.json: 068b3e677473d5f84cb40b8b0bc7a8a465b1ac99b6d2092210b6d3ab0d85d25e
- extracted summary-evaluation.json: de25a4a46969e041ebf71501ad4b4abdc76d0562eaf89b26238963c5fb8fe080

Exact candidate source archive artifact 15480709395 outer SHA-256 7ca335fbe4ac1df3053272ad469b32295d0a5ef58ee1ffee1f5599fd5ec0d2e2; inner source ZIP SHA-256 3168c271f5f95195fe5ba0d7f1db3037f85526e5b48b48ca587bdedd32b0d2b8 matches manifest at exact parent.

## Failure and candidate

The real dev-el-en-people-and-roles output returned "Nick sent the text to Elena, not to Elena." The existing distinct-name guard correctly rejected it, but the general recovery paths did not apply. This candidate uses reversible occurrence markers for a narrowly eligible pair, not a glossary-only retry. It requires the existing collapse guard, known Greek-to-English direction, whole source segments, a unique same-entry pair of article-marked equal-length transliterated forms differing only in their final character, and the unchanged source byte cap. It declines reserved source collisions, unmasked occurrences of the same forms, ambiguous pairs and excessive marker counts. Articles and prepositions remain in the source for translation. The names are restored from the source-derived ledger only after exact marker membership/count validation; extra literal protected names and known aliases are rejected. The complete result still passes existing article, name, number, language and other final guards. The existing single extra inference per phase is shared with copy/repetition/reference recovery. No extra inference allocation or replay of accepted batches.

This narrow heuristic is not general NER, a Greek inflection resolver or semantic role verification. Marker placement can still alter meaning even when marker counts match. Transliteration and grammatical fidelity require actual model review; a failed retry must not be presented as a completed translation.

## Verification

Screened all 23 parsed actual translation inference replies, using exact source cores and whole-segment status from the retained report: only the observed distinct-name case was eligible. Offline integration of the exact source and actual rejected reply with synthetic protected response preserved source metadata, restored Eleni and Elena and used exactly two requests. Tests include missing, duplicated, moved, invented and case-damaged markers, extra literal names/aliases, existing final article guard, source collision, unmarked source occurrence, byte cap and shared retry. 12 new regression cases and 593 selected language, robustness, configuration, lifecycle and workflow-contract tests passed locally (no actual new model inference). Exact tested Git blobs:
- enhancements.py: 5f31cedda0bf379af032551d251c17bb6f82e5cd
- tests/test_translation_protected_names.py: 1f3f981dcbd9831f058f2d1af81709f365fff51b

Remaining: actual new inference, semantic review, broader speech and speaker quality, provider availability, and whole-machine/long-recording resource fit. No release gate or advertised requirement weakened. No manual redundant hosted runs dispatched.
