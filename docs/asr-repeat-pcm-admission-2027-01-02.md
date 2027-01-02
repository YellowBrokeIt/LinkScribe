# Repeat advisory PCM admission — 2027-01-02

Parent 149588fa8eec7d96ed091bb962459f51caa13948, verified 237 ahead and zero behind draft feature head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Read V1-RELEASE-GATES.md and parent source-ascii-authority evidence. The repeat advisory accepted non-finite waveform samples despite the independent island scan rejecting such input. This also affected sub-ten-second recordings for which the island scan does not run. When a repeat advisory would be emitted, validate PCM in bounded 480,000-sample blocks including the partial tail. No change to transcript, timing, repeat score threshold, provider policy or acceptance criteria. This is a defensive diagnostic correction, not evidence that native decoding produces invalid samples.

## Verification

Recovered archive 149986a; reconstructed exact parent asr_coverage_review.py blob 2d011c3e9b59216194f4f300a02a780305bb2cff. Parent 3/21, candidate 21/21, combined 135/135 in 1.66 seconds; wall 3.78 seconds; peak process RSS 134916 KiB; exit 0. Eight retained English/Greek PCM cases passed the existing hash-bound scalar scan parity check. Native inference not executed. Eight unchanged regression test blobs matched the parent.
Command: PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 /usr/bin/time -v python -m pytest -q tests/test_asr_repeat_pcm_admission.py tests/test_asr_repeat_overlap.py tests/test_asr_repeat_interval_identity.py tests/test_asr_repeat_review.py tests/test_asr_review_timestamp_admission.py tests/test_asr_coverage_review.py tests/test_asr_coverage_union.py tests/test_asr_coverage_overflow.py tests/test_asr_coverage_scan.py
Candidate source blob 3b5c2341a11f44fdbe1dc01f9a3bc380dee31793; new test blob ee617b8846b50cb2989afa80c258d9bb17c3320e.

## Blockers

Direct Git access failed DNS; av, faster_whisper, ctranslate2 and yt_dlp absent. Rechecked four exact feature-head push workflows: all failed. Ubuntu job 159211952554 log retrieval again returned HTTP404 BlobNotFound at 09:18:37 UTC. No redundant hosted execution dispatched. The bounded repeat check adds a linear scan only for repeat candidates; full workload/resource and bilingual semantic gates remain open. No version or gate change. Publish separately with expected-head protection, preserving draft PR #2 and master.

## Maximum-duration advisory probe

Ran the accompanying standalone probe against the exact recovered parent and tested candidate (Python/NumPy, synthetic constant float32 waveform at 16 kHz, 7,200 s, 115,200,000 samples / 460,800,000 bytes). Both runs exited zero. This exercises the actual production advisory at the maximum admitted duration, without running a recognizer. The observer counts actual inputs to NumPy isfinite.

| Case | Parent advisory | Candidate advisory | Parent elapsed | Candidate elapsed |
| --- | --- | --- | ---: | ---: |
| Finite PCM | emitted | emitted, identical | 0.0739 s | 0.0965 s |
| NaN at last sample | incorrectly emitted | absent | 0.0755 s | 0.1005 s |

Maximum finite-check input remained 480,000 samples in both versions. Parent finite/invalid check calls: 241/240; candidate: 481/480. Peak process RSS (including the entire waveform and Python/NumPy): 546580 KiB parent, 545876 KiB candidate. These are single-run observations, not proof of a performance improvement or whole-application resource qualification. The candidate adds approximately 23–25 ms in these observed advisory calls. The new bounded scan does not allocate a second waveform.

Reproduction: execute `python docs/asr-repeat-pcm-resource-probe-2027-01-02.py /path/to/asr_coverage_review.py` separately for the exact parent and candidate, optionally with `/usr/bin/time -v`. The retained eight-case waveform report also matched repository blob d90e7d3036f04ab7dfd59f6d42d0167569277675. Reattempted download of a compatible PyAV binary wheel with zero retries and 5 s timeout: no matching distribution available in this environment. No cached Hugging Face or Torch models were found in the default cache paths; pip's cache was unavailable. No native model test or full application gate is claimed.
