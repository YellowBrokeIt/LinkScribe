# Coverage review: recognized sample union — 2026-12-29

Parent cumulative checkpoint: bef9e70282bc9e0d7958b7eff8459308c08209fd. Draft PR #2 feature head observed: c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Version remains 0.3.0.

## Defect and correction

The existing advisory claims to test meaningful overlap with the union of cues, but checks only the first interval's position against the two island boundaries. A 125 ms interior cue suppressed advice for a four-second sound island, and two disjoint 250 ms overlaps at opposite edges incorrectly produced uncovered-sound advice. Overlapping tiny cues could also suppress advice. This is not a speech detector or a proof of missing words.

Measure the actual union intersection of admitted cue samples with each digital sound island, without double counting. Keep the existing 250 ms tolerance, all duration/island limits, native options, repeat review, warning wording, ordering and three-area cap. An interval spanning multiple islands remains eligible at each. No recognition, translation or transcript mutation is introduced.

## Local verification

Exact recovered parent production blob: 5714d6be70f1343e707a26698a920f4b0900fd3e (local git hash-object matched).
Tested candidate production blob: 493b72ae9deba1c227f693b4587b64d838e58aff.
Tested new regression blob: 6b1da4bfede26a4977008a1f4fa2e2f8512ba928.

- Parent: 7 passed, 5 failed (interior 125 ms; two interior 125 ms; two edge 250 ms; overlapping interior intervals; independent sample-mask comparison).
- Candidate: 12 passed, including 60 deterministic randomized comparisons against an independent per-sample Boolean mask, and immutable PCM/Greek text checks.
- Combined: 42 passed, 3 deselected in 0.42 s. Exact original test_asr_coverage_review.py blob e723b8c00428e9aa06f76901e245d085e02957f3 and test_asr_coverage_scan.py blob a09a682d052de71380eaa8243ceb9449fbd018f9. Two full-app tests and one retained native PCM fixture test were not run.
- Single synthetic 30-minute PCM benchmark (18,000 cues, 600 sound islands): 0.0477 s advisory processing, 207.6 MiB process peak RSS including allocated PCM. No whole-machine/model resource conclusion.

Commands: PYTHONPATH=. pytest -q tests/test_asr_coverage_union.py ; PYTHONPATH=. pytest -q tests/test_asr_coverage_union.py tests/test_asr_coverage_review.py tests/test_asr_coverage_scan.py -k 'not test_application_persists and not test_advisory_failure and not test_actual_retained'

## Scope and blockers

Direct clone failed DNS; faster_whisper, PyAV and CTranslate2 unavailable locally. Rechecked actual cumulative workflow 51791080374, job 160112353523: completed failure; log request returned HTTP 404 BlobNotFound on this run. No redundant hosted job dispatched. Actual retained PCM replay, full current application integration, fresh native bilingual recognition, browser, provider, packaging and semantic/resource qualification remain open. No acceptance gate weakened or closed.
