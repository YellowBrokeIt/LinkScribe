# Isolated full-recording ASR temperature comparison — 18 December 2026

Feature and draft PR #2 at d4d952d45b05178fe074946019ea724d6c5d30e0; staged parent db0bfd88a64634f88691ce5e3aa9d0ff761adedf. Preserve both branches and stable master. The new comparison is QA-only, not a production decoding change.

## Observed failure and direct replay

Retrieved original live-source artifact 17231502012 from job 155172346298. Provider-report SHA256 26f14eeac50f7c1bb16b0f4b027919621c2c8556dae778ba8618920ec421a7a6. Actual raw segment 106 begins 735.5400000000001s, ends 736.74s, in the 734.1453125s recording; temperature 1.0, avg log probability -2.0896827726799825, no-speech score 0.5884386897087097. The saved job is an error with no transcript. Actual resolved ordinary options already disable previous-text conditioning and VAD. Source https://github.com/SYSTRAN/faster-whisper/blob/master/faster_whisper/transcribe.py documents previous-text failure-loop risk; that option is already false here, so no change to it is proposed. High-temperature fallback is a hypothesis, not a confirmed cause.

Recovered exact feature source ZIP artifact 17231640451, inner SHA256 290039ecf61076296683a2b001af799e00cbe9fb6b14fd2d04f00e4605bac1ca. Local app.py Git blob 6a82c1c04b519971026a744675bc75e9bf7a4230 equals staged parent. Replayed all 106 actual retained native segments in the actual production recognizer with synthetic nonzero PCM of the measured sample count: both arm adapters reject the last invalid start, with all 106 raw segments preserved. No new speech inference is claimed. This verifies the comparison cannot pass by clipping or suppressing that bad result. The new maintained regression also reproduces the final segment directly.

## Candidate comparison

One isolated QA job compares the default temperature fallback and zero-temperature-only decoding, resetting CTranslate2 QA seed 1729 per arm. Uses one ordinary acquired Dailymotion input and production PCM frontend, requiring historical media hash, PCM hash, sample count, model revision and weight hash. Both arms share the same PCM object, native model and actual app recognizer admission; reference words are used only after recognition. The experimental proxy alters only temperature, verifies effective options, captures native results incrementally, preserves partial failures, closes generators and checks input immutability. Full-recording four frozen late-dialogue anchors and physical guard remain unchanged. Two existing owned silence/noise cases and two exact-hash licensed English/Greek development recordings at ordinary and derived -20dB volume precede acquisition, so they still run if provider access is blocked. The quiet transform is on current bounded decoded PCM, not asserted to reproduce the earlier float WAV hash. Candidate word errors must not exceed the baseline on these development controls; no broad accuracy threshold or semantic approval is implied. Process cumulative peak RSS and per-arm wall time recorded; not whole-machine qualification.

Production source remains unchanged. This harness exercises the production recognizer but not the complete HTTP/persistence/batch pipeline; no alternate provider access, login workaround, or audio substitution. A single isolated workflow is scoped to the review branch and these files, bounded to 30 minutes with a 24-minute inference step and always-uploaded partial evidence. No redundant full feature matrix requested. Native execution is not yet verified.

## Local verification and limitations

10/10 focused tests, including production final-segment replay; 52/52 selected compatible ASR timing/VAD/checker tests (one native decode test excluded). Initial broader command: 52 passed, 18 failed because local PyAV/faster-whisper absent. Local offline pip install failed (no wheel). Native inference unavailable here. No user Linux testing requested. Direct git DNS failed; source archive and GitHub connector used instead. Both ordinary FLEURS fixture SHA256 values match frozen manifest. Workflow YAML parsed locally, branch and timeout confirmed.

Locally tested Git blobs:
- tests/probe_asr_temperature_followup.py d1da7dcc0b139f547dc9c04e65ed63139724a240
- tests/test_asr_temperature_followup.py 35f367626013b0d249677e67fa98dca2648274fc
- .github/workflows/asr-temperature-comparison.yml f2d6516dadd1a3f5c2b6bfbdc292f6239a57f6d1

Do not promote zero temperature without actual paired inference, independent tail and speech-quality review, and full app verification; an execution success is not a release gate closure. No version, production default, provider policy or existing acceptance gate changed.
