# Native no-speech probability admission — 2026-12-29

Parent cumulative review: 1d3384c02342568a9a6c6a1a075de14aa1cd721e; draft PR #2 head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Read the current release-gates document, parent feature evidence and latest cumulative evidence/comment #8176611277. Parent app.py blob fc2089631083349243f755202df24d1c4b3071c7.

## Reproduced defect and correction

Whole-recording silence corroboration formerly treated boolean True and probabilities greater than 1 as evidence of silence, even though advisory review already rejected them. Extremely large integers raised OverflowError during math.isfinite, misleadingly reported as a decoder failure. This could discard otherwise admitted English/Greek text. Python behavior independently documented at https://bugs.python.org/issue47121.

Normalize once using the existing advisory probability contract (exact int/float in [0,1]); an invalid or missing score remains unknown, not positive evidence of silence. The original strict threshold comparison and VAD requirement for genuinely high probabilities, complete input, text/timestamp validation, recognition options and advisory semantics are unchanged. No new model call.

## Local verification

Executed the complete recovered production _recognize function with recovered interval/admission helpers and real NumPy arrays; native decoder, speech engine, VAD and advisory-review boundary were controlled. Fingerprints of tested parent/candidate recognition function (character count/FNV-1a) matched the connector source: 10767/b3d4d8fe and 10932/90f59da6. Test source 3317/b7d0c1e8. Parent 28/36 passed, eight failures: True and above-one wrongly produced a no-spoken-words error, extreme positive/negative integers produced misleading decode errors, each in either cue position. Candidate 36/36 passed (0.06 seconds). Eight controls verify valid high scores still require corroboration, including 1 and threshold-adjacent values. All unknown/low-score controls verify preserved exact bilingual text, times and audio, no VAD call, and the same normalized score delivered to advisory review.

The maintained test imports actual app/dependencies; local execution was an isolated harness, not full application integration or genuine native inference. Git clone DNS failed. Exact feature workflow 51499765900 API job 159155250522 returned HTTP 404 BlobNotFound on this run; its job metadata had no steps. No duplicate hosted run initiated. Cumulative changes remain on a separate review branch, not merged into draft PR #2, because full cumulative application verification is unavailable. Existing release gates, version 0.3.0, model configuration and provider policy remain unchanged.
