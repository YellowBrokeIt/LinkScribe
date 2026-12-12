# Financial-marker recovery manifest and collision admission — 3 December 2026

## Exact parent and actual observed failures

Parent: e0731f88af07f4d33b4435640aa0495c371f3876, draft PR #2. The [platform suite](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46994235473), [browser](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46994235635) and [candidate installation](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46994235450) completed successfully. [Independent QA 46994235453](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46994235453) passed Python 3.11/3.13, fresh Linux installation and real upload/PyAV/Whisper/SQLite/export jobs; both actual language jobs failed.

- Translation job 143869750814: 7 automatic passes, 4 reviews, 1 error, all 12 cases completed. The retained financial retry now returned a valid JSON response, not HTTP 500. It changed the required marker `[[LSAMT_B]]` to `[[LSAM:AMT_B]]`. The current strict guard rejected that response correctly. The new server log was retained; it does not retroactively diagnose the earlier missing HTTP 500 evidence.
- Summary job 143869750822: 5/6 structural passes. The long Greek case failed in 908.52 seconds on a 1,147-byte first ordinary-note reduction, before reaching the newly targeted second reduction. The successful JSON stop contained 220 characters ending with the incomplete Greek word "χρονο". The unchanged guard rejected it, and original transcript and exports survived. Do not count the prior targeted reduction correction as verified by new actual inference.

Translation artifact 15667484621, ZIP SHA-256 dfea19a4c799d19a9d1de2035d486fb8c31447975fd1ffe67fe9f9976b2cf74e. Summary artifact 15668468398, ZIP SHA-256 15d47d77e6eaf598a8802d072f97491a28d36465aa2d94b0e1a44b8275ab2a95. Both include the newly captured Ollama log. Source candidate artifact 15667176285, outer SHA-256 fe202a6973dde87ca6c4691cf1b4718d341ff2ef08b9da05734f596f588b07b7, manifest-bound source archive SHA-256 e77344dee1daf1ccebff33af5d7556a064d6cf49bcf64f1ccb60b64593506516. Direct Git checkout still fails DNS; exact source recovered from archive, matching parent production blob 840d7d00e1f0cf9061f69d3462279e74fa0701cc.

## Candidate

The observed malformed marker prompted a local negative-control reproduction: the parent accepted a stray malformed marker (or unbalanced/unknown double-bracket token) in addition to all correctly returned financial markers. The new recovery reserves double brackets only within the masked path, declines masking if original prose already contains that syntax, rejects leftover double brackets after restoration, and retains the original unmasked recovery when source syntax collides. It does not repair malformed marker identity by guessing, loosen any checks, or remove source syntax.

The existing single retry now gives the model the exact ordered marker inventory per input id, including empty entries, with target-language instructions rather than an ellipsis example. The inventory is bounded by the existing 26-marker and batch limits. Source JSON, schema, model, decoding options, timeouts, retry count, and final numeric/unit and language guards are unchanged. The system prompt is longer: in the actual replay serialized JSON bytes rose from 2221 to 3301 using default ASCII escaping. Actual runtime impact and compliance are unknown.

## Local verification

- New focused tests: parent 1 passed / 10 failed; candidate 11/11 passed.
- Candidate focused copy, partial-copy and financial suites: 76 passed.
- Candidate translation/MariAN suite: 496 passed; combined summary/Greek-summary/translation suites: 693 passed. These are selected local tests, not full application tests.
- Exact transport replay with LINKSCRIBE_OLLAMA_THREADS=4: first inference payload matches artifact exactly, retry matches except system text, 2 inference calls and 1 unload acknowledgement; actual corrupt model response still rejects and source is unchanged. Successful corrected replies in tests are synthetic. Initial replay without the thread setting differed from the hosted options; corrected replay verified equality. No new model execution.
- Tested production blob b34581f173d079e9ff6d14147690b2297cd53772; focused test blob 358ba0e92df576236df688994d18afb333181c5c.

## Remaining

New actual model evaluation and independent semantic review, persistent long Greek summary instability, provider access, broader acoustic accuracy and full-machine/long-recording resource fit remain open. No version or gate changed. Version 0.3.0 remains draft.
