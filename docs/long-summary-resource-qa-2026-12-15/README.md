# Live long-summary resource accounting — 15 December 2026

Exact parent: `8b26cf207bcfc7902bb61da9430af8287dbfbb41`, feature branch and draft PR #2. Version 0.3.0. No production code, model, fixture, provider policy or release requirement changed.

## Actual parent workflow evidence

[Independent QA 49453803512](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49453803512) completed successfully, including both Python suites, actual upload/Whisper/SQLite/exports, fresh Linux installation, all three real language jobs and combined exact-source summary coverage. [Platform tests](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49453803484), [browser](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49453803682), and [archive](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49453803480) completed successfully. The prior blocked fixture has therefore been verified at its corrected head.

Actual translation job 152234542925: all 12 cases completed, 9 automatic passes/3 reviews/0 errors. The long English archive now completes, but retained output still contains material meaning/grammar errors (e.g. bringing microphones is changed to deciding to bring them, storage box is corrupted). The object-and-time automatic pass changes the returned folder into a lens. Distinct names and Greek grammar are still not generally reliable. No semantic approval.

Actual summary jobs 152234542864 and 152234542787: six structural passes; long Greek 1461.881 s (24 min 21.881 s). Spot review finds awkward and corrupted Greek prose, and the long English summary presents room capacities as visitor counts. The long Greek report includes actual verbatim excerpts of final responsibilities and volunteer contrast but still lacks general faithful prose. Structural coverage is not semantic approval. No model-quality gate closure.

Recovered artifacts (ZIP SHA-256; evaluation JSON SHA-256):
- Translation 16840398566: eb2f6cba27ab85ce7a0a2c84673bb51b2725d444c315ea602f2de595809b3f11; 35874253645c1456d3280bebce45610a639cba4655ef3552f5a966638681fba3.
- Summary 16840342055: 9a1eecb6cfb9785af5ceef64c30d7db2a560d8ca3a0b5862485f52e8855104fa; 4429ceb7b9457eca6340cadb0d32e753d3d4f7a1ab111d54bad64bc6885731c5.
- Long Greek summary 16841891209: 6836a0267b4e66de20f11f228311abe8a494a68772719db43be3a360277664cc; 75cfd121b916c6d6d9e0731db33ba7223201b9fdfa9a3313ee4d67682df1e078.

## Implementation and decision

The shared resource sampler now reads each visible cgroup's real hierarchical memory.events through the actual process mount. It tracks threshold pressure (low/high/max) and OOM counters, retaining baseline/last values, counter-file scope identity and sticky invalidity on counter resets or changing keys/identity. Missing/malformed counters remain unavailable; memory usage measurements stay independent. A stopped, complete observation is required for deltas. Ancestor counters overlap and are never summed; they include unrelated activity. Hidden ancestors, migration between samples and unsampled peaks remain limitations.

The existing long-Greek hosted job now runs the same evaluator once through the existing resource wrapper, retaining the exact summary artifact, an independent memory report and evaluator log. It uses the previously documented 6144 MiB process-RSS experiment ceiling (not a whole-machine acceptance criterion), with the outer 35-minute job deadline unchanged and no additional model inference or separate hosted run. The wrapper's failures propagate; structural summary coverage is still evaluated independently. Other shards keep their original commands. This is a measurement checkpoint, not a language fix.

## Local verification

Direct git clone DNS failed. Exact source was recovered from candidate artifact 16839237454, whose manifest binds the parent and inner ZIP SHA-256 d7075dd2e7b609f17020f192b2523e07e92021ab33c09020b6336bd4e30f4522. All four parent blobs match the published identities. The eight new resource controls failed against parent implementation; three workflow controls (two updated dispatch expectations, one new contract) failed against parent. Candidate combined resource/summary/workflow/real-Ollama report/speech setup/runtime download tests: 54 passed. Changed Python files compile. No actual model execution locally.

Five real kernel cgroup reads around a controlled, non-model child allocation: baseline 806211584 bytes; observed peak 952995840; final 806817792; child RSS 164753408; visible memory.max 4294967296. All six observed event counters (low, high, max, oom, oom_kill, oom_group_kill) had zero deltas over those five reads. The test child was terminated and reaped. This validates actual kernel counter acquisition and scope only; no model, browser, or whole-machine fit is claimed. Counter reset/missing/malformed and ancestor effects were exercised in controlled fixtures. No deliberate memory pressure/OOM was induced.

Tested blob IDs:
- tests/smoke_full_local_workflow.py 371e2de1b1daf77e8364ca5b6c001de726575c68
- tests/test_workflow_memory.py 05b7627331b8c7af56fabb700ca8608eb2cee974
- .github/workflows/independent-qa.yml 9878d5a7369a7aefef90bbb1bdcedae629779926
- tests/test_quality_workflow_contract.py 28a1c076c0f688ce263c4e8e1935cdbe0be12bc6

Fresh native measurement, CPU/browser/OS headroom and combined long recording under a modest-machine limit are unverified. Provider restrictions, broad ASR/speaker and bilingual meaning remain open. No acceptance gate weakened or closed; no version bump or release.
