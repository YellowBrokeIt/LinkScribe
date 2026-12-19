# Diagnose the strict late-dialogue boundary failure — 2026-12-17

The actual 050bae7 live-source run 49983152567 was recovered from artifact 17082914691, not rerun. Its frozen 510–529s anchor failed: the fully contained segment was only “Yeah”. Inspection of both stored records and raw ASR constructions established a more precise cause than the first checkpoint's brief “anchor missing” wording: the required text is actually present in a segment at 509.18–520.18s, starting 0.82s before the strict lower bound. This is a segment-boundary failure, not proof the phrase was omitted from the transcript. No word-level alignment evidence establishes its true spoken time. The adjacent transcript has other errors, so this is not semantic approval.

The maintained restored-policy checker now attaches diagnostic-only raw boundary-crossing matches to failed anchors. It does not modify the frozen checker, widen time windows, substitute text, change any pass/fail condition, or infer word timing.

Two new controls failed on the parent (missing diagnostic field); 8 existing tests passed. Candidate:
- PYTHONPATH=. pytest -q tests/test_asr_restored_tail_followup.py tests/test_asr_dailymotion_tail_followup.py --disable-warnings: 36 passed.
- PYTHONPATH=. python tests/check_asr_restored_tail_followup.py /tmp/lswork/live/provider-report.json --output /tmp/lswork/replay-tail-diagnostic.json: expected exit 1, same failed verdict. Independently compared all 28 checks and the four original anchor records against actual hosted output: identical. Newly recorded diagnostic: start 509.18, end 520.1800000000001, text " The world's changed Celia." Replay SHA-256 c25df24dc326de3f4b9c331d23215ab2f2f298f68163bc09adeaaa76a07101e6. Original artifact ZIP SHA-256 7f48893b76e06958091e2ce386ba88d6eac6dde2fea5d35f12e9692752f03c3c.

Exact tested Git blobs: tests/check_asr_restored_tail_followup.py 1f15764e836cd50bfcc1fe3dbaac8c02280ce00b; tests/test_asr_restored_tail_followup.py d2a4988a7bdb6081700dfd7f1f2a627166d2b02c.

No production ASR changes, provider bypass, or fresh native inference. The speech/timing gate remains failed. This diagnostic supports choosing an actual timing/recognition investigation instead of assuming missing words or rerunning the same full workflow indefinitely.
