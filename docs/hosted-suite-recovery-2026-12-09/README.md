# Hosted execution recovery — 9 December 2026

Exact parent: a038ad8b9df17738e59f8704262dd85816dee293. Draft PR #2. Version 0.3.0.

Hosted runners resumed execution on this parent. The [PR matrix](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48386138330) and [push matrix](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48386116938) failed in the unit/API step, not at runner allocation. The actual Ubuntu log (job 148597035561) reports 39 failed, 3754 passed, 26 skipped, 56 subtests passed. The independent Python 3.11 log (job 148596959442, [run 48386117017](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48386117017)) reports the same counts. Real upload and Ollama jobs were skipped by the failed prerequisites. Fresh Linux installation succeeded in that run. The [source archive](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48386116930) was built, downloaded, provenance-checked and installed successfully. [Browser QA](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48386117126), job 148596959774, reports exactly {"complete":true,"result":"pass","counts":{"pass":37},"asr_mode":"real","asr_executed_successfully":true}. Link/batch fixtures in browser tests are controlled; this does not establish live provider availability.

## Actual failures and correction

All 39 reported failures belong to four older fixture contracts:

- 30 saved-record recovery cases created an empty options object, then invoked the worker with explicit audio/el/tiny options. The newer claim guard correctly raised "Saved batch settings changed before processing; no media was retrieved." Persist the actual worker options (deliberately omit the backward-compatible highlights flag), use the real source parser and retain every damage/isolation/export assertion. Add an explicit durable-language mismatch case proving that pending work never starts and existing saved content remains unchanged.
- 4 rollback fault cases assumed a pre-existing interrupted work directory would be deleted. The newer recovery contract preserves directories it did not create. Require cleanup of interrupted audio and preservation of an existing retained export; continue to require removal of newly reserved empty directories, released capacity and preservation of unrelated active jobs.
- 2 metadata reuse cases supplied an invented provider ID unrelated to the requested Dailymotion link. Use the actual parsed source ID in both success fixtures; add explicit mismatched-ID rejection before transfer.
- 3 warning-boundary cases treated empty database TEXT as an empty JSON object. The newer provenance reader reports damage. Distinguish invalid empty text from a valid empty object; retain byte-preservation and warning boundary assertions across all three SQLite encodings.

No production checks or release gates were changed. These corrections align old fixtures with existing production contracts, rather than disabling failure detection. The exact candidate full hosted run is required; no passing candidate count is claimed before execution. Direct local Git access still fails DNS and native transcription dependencies are missing, so the exact full app cannot be tested locally in this environment. No extra manual retry dispatched; the new commit will trigger the normal configured workflows.

The recovered parent browser and installation results are useful but do not close bilingual semantic quality, live provider, speaker, long-resource or release gates. 
