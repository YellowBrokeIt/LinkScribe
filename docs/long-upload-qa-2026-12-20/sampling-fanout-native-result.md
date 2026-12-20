# Native fallback sampling screen — 2026-12-20

Decision: **reject best_of=1 for production**. No release gate change.

[Exact experiment](https://github.com/YellowBrokeIt/LinkScribe/commit/c2ddb806159d961251f7732f2d03b19fd65c08fd) · [Hosted run 50591093064](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/50591093064) · artifact 17351278248, independently downloaded and checked SHA-256 `8cef8dd35d74c9c0338f3c5fd1171b073b61247b0a204b874193bea53d83db0c`.

Actual native model: Systran/faster-whisper-small revision `536b0662742c02347bc0e980a01041f333bce120`. Both variants used the same 170.5795625-second generated English prefix (315 reference words), SHA-256 `5fb0a192d7a1afa42efac06704d9a162b8fd914f2b797813f8da45de15dd2304`, seed 173, identical ordinary application recognition arguments, separate cgroups with 7838314496-byte cap and no swap.

| Metric | Baseline default best_of=5 | Candidate best_of=1 |
|---|---:|---:|
| Native application elapsed seconds | 91.271349144 | 38.373124044 |
| Peak process RSS bytes | 1497411584 | 939790336 |
| Word errors | 3 | 30 |
| Substitutions | 2 | 6 |
| Deletions | 1 | 24 |
| Insertions | 0 | 0 |
| Marker check | pass | pass |
| Compression threshold failures | 30 | 25 |
| Log probability threshold failures | 0 | 1 |

Both inference processes completed and resource scope checks passed. Hosted focused tests: 59 passed. Comparison correctly exited nonzero: same controlled inputs=true, speedup_fraction=0.5795709781449792, screen_pass=false. The candidate deletes 23 additional reference words and introduces artifacts such as "how200" and "burntear". The 57.96% elapsed-time reduction is not acceptable because transcription fidelity regressed. Neither synthetic prefix establishes natural speech performance or full recording accuracy. Do not promote this change or rerun the identical comparison. Evaluate less destructive alternatives separately against unchanged fidelity gates and natural bilingual speech.

Full two-hour native qualification remains failed: run 50586008935, artifact 17350408041 SHA-256 `8838e430f8d648928ab4d57e49da2efda3022c3a356269b0c35d55413005b8ae`, worker timeout 1500.665967426s, latest seek 58:23.640, RSS 2396045312 bytes, cgroup peak 2411225088 bytes, zero limit/OOM/kill events, zero swap. Earlier run 50580567843 RSS 7410057216 bytes; separate generated audio hashes mean this is not identical-input A/B evidence. No completed transcript, anchors, exports or restart verification for full two-hour audio. The lower memory does not establish a release pass.

Independent application usability checkpoint [fffbf468](https://github.com/YellowBrokeIt/LinkScribe/commit/fffbf468b5bce51d0c4c41b2d62cf49e9678868c) stages validated recognition timestamps, not an ETA or percentage. Feature head at verification: 4292107964e5327707ccbfa0a7491f063f792c2b. See its docs/recognition-progress-2026-12-20/README.md. No production feature branch or stable branch advance.
