# Advisory timestamp admission — 2026-12-29

Parent cumulative checkpoint: cf4bc4e94d024c35cec787899f4aa7f0a0e330cb; draft PR #2 feature head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Read release gates and continuation comment 8179394234 before selection.

## Defect and change

Both coverage-advisory branches could raise OverflowError when math.isfinite attempted to convert an oversized integer or Fraction timestamp before checking the physical interval. The recognition caller already catches advisory failures, so this is not a demonstrated transcription failure: it is a defensive diagnostic-contract repair. Malformed timestamps now yield no advisory evidence as intended, with the same type, physical-bound, order and text requirements. No recognition, speech probability thresholds, region selection, timestamp rounding or source data changes.

## Verification

Recovered complete production asr_coverage_review.py; exact parent Git blob 493b72ae9deba1c227f693b4587b64d838e58aff. Candidate blob 55eabd253cb0896c9d6126ae6d47813ab6c9c7b4, regression test blob e1d1b0ce5a8e2c3566258ee8a5fe49e344bfe6fb. Python 3.13.5, NumPy 2.3.5, pytest 9.0.2. Real local execution with synthetic waveforms: parent 17 passed / 9 failed (0.44 s), actual OverflowError tracebacks; candidate 26 passed (0.11 s). Controls cover malformed start/end, shorter recording repeat branch, ordinary and NumPy numeric types, Fraction, bilingual text, unchanged waveform/rows and low-score run interruption. No native recognizer, full application or user-workflow quality approval claimed.

Direct git ls-remote failed DNS again. Exact feature PR Ubuntu job 159155279324 log retrieval returned HTTP 404 BlobNotFound on this run. No redundant hosted execution. Keep cumulative checkpoint separate until full application qualification. Version remains 0.3.0. No release criteria weakened or closed.
