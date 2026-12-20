# Native Large-v3 physical windows and noisy-pause follow-up (2026-12-20)

Actual run: https://github.com/YellowBrokeIt/LinkScribe/actions/runs/50636658242
Artifact 17369848354, independently verified ZIP SHA-256 `ec082c9e9999b8e1321a7845d93a81fa56f2e50d38b5f9e0239027f76fff8d8b`. Native logs show 27 preflight tests, worker service 131.902 seconds, zero reported swap; worker-reported peak RSS 3,275,583,488 bytes (3123.84 MiB), not whole-machine peak.

| Case | Small physical (prior evidence) | Large-v3 physical | Large-v3 recognition time |
| --- | --- | --- | --- |
| English | 14/90 errors | 3/90 (3 substitutions, 0 deletions) | 37.865 s |
| Greek | 42/146 errors | 19/146 (17 substitutions, 2 insertions, 0 deletions) | 85.131 s |

Source and decoded hashes match the frozen input metadata; complete contiguous coverage across 6 and 10 windows and 8 and 12 projected segments. Saved/projected times are physically bounded and ordered. One English raw native end exceeded its slice by 0.01 s and was clamped; raw evidence unchanged. Both nonspeech controls returned explicit no-spoken-words errors; noise raw hypothesis was "Thank you" with an out-of-range end, not a clean model output. Name spelling remains wrong in English and Greek; the first Greek collision passage changes "πρόσκρουση" to "πρόσκοψη". Some other differences are orthography and numeric formatting, not necessarily meaning errors. No promotion or fresh validation approval.

The earlier recordings have inserted digital-zero gaps, which could overstate boundary robustness. New isolated diagnostic creates derived PCM copies with deterministic +/-16 integer sample noise, preserves reference and source sample count, binds parent/derived WAV and decoded hashes separately, and compares the existing exact-zero partition against conservative adaptive peak-based pauses. Both use the same Large-v3 model, unchanged decode settings, exact original source identities and capped processes. No reference annotations inform the partition; no sample is removed. Threshold is a heuristic capped at .003 full scale, not a speech classifier, and can split quiet speech or miss gaps in variable background noise. Hard boundaries and first-window language detection remain unqualified. This deliberately synthetic noise stress test is not a continuous natural-recording or held-out accuracy test.

Local focused tests: 13 passed; tested Git blobs `2f66a50d39f2fcc6d2895e40b7fcd804aaf9eabe` and `a2e360600b50743f8dcd3bbd7da45756ad20d532`. Native execution of the new comparison is pending. No production change, new release gate closure, or stable-branch update.
