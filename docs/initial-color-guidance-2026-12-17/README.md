# First-request contrasting color guidance — 2026-12-17

## Baseline and actual failure

Read draft PR #2, the actual feature ref, docs/V1-RELEASE-GATES.md and the latest continuation and saved-highlight evidence. Exact parent: 050bae784eff19d05ad91829ab750be531498939. Reconstructed local source from candidate archive artifact 17083507270. Inner ZIP SHA-256 ced51599b673d420201f3b30d7add7e7fdda6bf7b8bb2a4afa2ce04a34026f6a matches its manifest; parent enhancements.py Git blob b41c20cc815a4ec4fb4a12296907e582f184b157 matches GitHub.

Independent QA run 49983152598: both Python API suites, fresh Linux installation, real file upload, both native summary jobs and combined summary coverage passed. Actual translation job 154069821332 failed (8 automatic passes, 2 review flags, 2 errors; no semantic approval). Downloaded actual artifact 17084303293, ZIP SHA-256 f3a84b3c69af2e08b557f8116749b55d5eb774c2e15882f4274c383f5d7174ef; translation-evaluation.json SHA-256 459d8d38a428f1243b6cc7f2b92ae72eab5007b6b4e57d74e00350925463e85d. In the objects/times case the model substituted green for blue and a lens for a folder. The single recovery returned English rather than Greek. The long archive case also failed. The request-only candidate moves bounded existing lexical guidance into the initial request when English contains two or more unambiguous differently colored concrete objects within a single entry. Other contexts retain the existing request, including Greek-to-English and single-object cases. Model, input text, response schema, retry count, and acceptance guards unchanged. No output substitutions.

## Local verification

Parent initial test run: 7 failures (one missing initial request anchor and six absent helper controls), 1 passed. Candidate focused tests: 8 passed, including verbatim replay of the actual initial and retry replies (both rejected without altering original source). Corrected reply used in request-contract test is synthetic, not actual inference. Final selected suite: 1395 passed in 12.97 seconds.

Commands from exact source root:
- PYTHONPATH=. pytest -q tests/test_translation_initial_color_guidance.py --disable-warnings
- PYTHONPATH=. pytest -q tests/test_translation*.py tests/test_long_translation_paragraph_entries.py tests/test_short_translation_copy.py --disable-warnings

Exact tested Git blobs: enhancements.py e6f8f2788fe5bbb13b37ca059d88a4d1ec5889b6; tests/test_translation_initial_color_guidance.py 44d43fba685f85d924b7502a0ed547e19817ab60.

## Additional actual regression observed

Live run 49983152567, jobs 154068825311 and 154068824781 failed. Artifact 17082914691 ZIP SHA-256 7f48893b76e06958091e2ce386ba88d6eac6dde2fea5d35f12e9692752f03c3c. Dailymotion full-recording acquisition, pipeline persistence, mixed batch and distinct restart passed, as did silence and white noise. The unchanged strict late-dialogue checker now fails 1 of 28 controls: 510–529s world-changed anchor missing (observed only “Yeah” in matching interval). All source/audio/model/decoder identity checks passed, so this is not evidence of a persistence or provider bug. Keep this failure open; investigate raw ASR behavior using same pinned audio rather than modify the frozen checker or inject reference text. Other providers still failed. No native recognizer is available in this local run.

## Limitations and next work

No fresh candidate inference: local Ollama unavailable. Direct Git access failed DNS; used verified archived source and GitHub Git objects. Publish isolated review candidate, preserving feature and stable history, to avoid redundant full hosted inference pending integration. Actual language quality, broader speech and speaker quality, provider availability, and whole-machine resource qualification remain open. No v1.0 gate closed; version stays 0.3.0.
