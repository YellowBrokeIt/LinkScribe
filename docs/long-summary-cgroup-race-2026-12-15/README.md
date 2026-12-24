# Long native summary memory result and cgroup sampling race — 15 December 2026

Exact parent: `5dea56861b3a7e7d0ec3dd7685e689ada650e16a`, draft PR #2. Version 0.3.0. No production code, provider policy, model, input, or release threshold changed.

## Actual exact-parent execution

[Independent QA 49462784081](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49462784081): fresh Linux installation, Python 3.11/3.13 API, real upload/PyAV/Whisper/SQLite/exports, actual translation (12 completed; 9 automatic passes, 3 reviews, 0 errors), and long Greek summary all completed successfully. Overall QA failed: direct Greek quotation/correction result was 665 characters against the unchanged 644-character admission ceiling; original transcript and exports preserved and saved warning correctly reported. Other four direct/English summary cases and the long Greek case structurally passed. No semantic approval: e.g. the direct workshop output omits the per-bicycle contrast. [Platform](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49462784012), [browser](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49462784014), and [archive](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49462784040) passed.

Actual long Greek job 152264466578 and artifact 16844188816: evaluator 825.856 s, complete wrapper 829.822 s. 2479 concurrent process samples, 4231.7 MiB peak RSS / 4206.3 MiB peak PSS, below 6144 MiB process budget. Host total 16759431168 bytes, minimum available 11199676416 bytes, no sampled swap usage; host-global and measured leaf OOM before/after counters zero delta. No whole-machine modest-device fit approval. The shared cgroup and event observation is explicitly incomplete: 2467/2479 samples, FileNotFoundError, no reported event deltas, no visible finite limit, shared cgroup sampled peak 10061701120 bytes. A process can exit between resident-memory measurement and late /proc namespace/cgroup acquisition; the hosted log records only the exception type, so the exact missing file is not known. This candidate fixes that reproducible race, not a proven diagnosis of every hosted gap.

Artifacts: summary 16843847325 ZIP SHA256 23665c79ca9e0fffa1ff0fe88c3995b92b320e1457d8af619bd1e72c5e13d3e7; long summary 16844188816 ZIP SHA256 1f8f25280880ff0e954b1eede540e05d67011799e785e9f3b5013e82d7ecdcba.

## Implementation and verification

Capture each measured PID's namespace/membership adjacent to its RSS/PSS observation, check process identity, and use the measured long-lived monitor as the mount anchor. Require exact scope coverage of all measured entries and identical memberships/namespaces; check the anchor's scope before and after the hierarchy read. If a previously observed short-lived process has exited, the original observation can be used rather than looking it up after exit. Missing observations, identity loss, differing scope, changed anchor, missing/malformed counters or incomplete sampling still invalidate cgroup conclusions. Diagnostics distinguish process scope acquisition from hierarchy acquisition. Existing sampled RSS/PSS, host RAM, OOM thresholds and no-approval flags unchanged. Sequential membership samples do not prove continuous scope or capture all transient peaks.

Direct Git DNS unavailable; exact source recovered from artifact 16843346329, manifest bound to parent and inner ZIP SHA256 3aaed3b093f3ebd4565af8a3238e450c41d805e29b0366ce8dfd9f2c02c57e15 verified. Parent blobs 371e2de1b1daf77e8364ca5b6c001de726575c68 and 05b7627331b8c7af56fabb700ca8608eb2cee974 matched published identities.

Four new regression cases failed parent (new scope API absent), 24/24 memory tests passed candidate; combined resource/summary/workflow/real-Ollama report/runtime downloader suite 54 passed. Changed Python files compile. Real local kernel probe: 20144128-byte RSS child sampled, then terminated and reaped. Late lookup reproduced FileNotFoundError. Captured-scope observation with the still-live monitor succeeded, same actual scope, current bytes 847687680 before and 831959040 after, visible limit 4294967296, six kernel event counters read without error. This validates the race reproduction and acquisition path, not model inference or resource fit. No new native run manually dispatched.

Tested blobs:
- tests/smoke_full_local_workflow.py e401c2277219e53e856fbb709c1d13eb45c7ef37
- tests/test_workflow_memory.py 6e96838a2086608fd694077c7fdb48f07a19f00c

Remaining: direct Greek length/meaning, translation and summary semantic accuracy, broader ASR/speakers/provider access, real workload scope sampling, CPU and modest-host combined resource qualification, packaged installation. No gate weakened or closed.
