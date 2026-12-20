# Physical-window native result and larger-model follow-up — 2026-12-20

Parent feature: 45b70c456f2fa63f7c1ff0bb97652eae673a4490. Diagnostic parent: fc39fb83251411504634811cd54858e66b5a1ab1.
The completed [native paired run](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/50631181993) retained artifact [17367898229](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/50631181993/artifacts/17367898229), independently downloaded ZIP SHA-256 0edaecbab73029caac0694405e84f80d32ab19fd7fa92206d12ca51852585215. All 23 preliminary tests passed. Actual Small results:

| Metric | Whole PCM | Physical slices |
| --- | ---: | ---: |
| English word errors / 90 | 35 | 14 |
| English deletions | 35 | 1 |
| Greek word errors / 146 | 53 | 42 |
| Greek deletions | 23 | 0 |
| English seconds | 10.464 | 17.181 |
| Greek seconds | 21.234 | 36.824 |
| Worker peak RSS bytes | 890773504 | 789790720 |

Both silence and noise controls rejected. Six English and ten Greek physical slices cover the reported decoded lengths without gaps. English restores previously omitted passages but renders Lakkha Singh/bhajans incorrectly twice. Greek retains material spelling/name and collision/concession errors. Neither model path qualifies for release. Physical slices also increase recognition time and the first-slice language decision and continuous-speech boundaries remain risks.

Follow-up: run the same physical slice diagnostic once with the already recorded full large-v3 model revision and required file hashes, same fixture audio identities, same decoding options, same four-CPU/7.3 GiB/no-swap containment and 240-second process deadline. Compare to the retained Small physical artifact; this is a development comparison, not fresh validation. No fixture reference enters the decoder. No production changes. Only one new expensive recognition variant; do not repeat the Small runs. The local parameterization controls use mocked native calls, not model weights. 16 local tests passed, including 4 model-binding tests, after correcting a fake iterator that lacked the native generator close method. Direct git failed DNS; published blob identity checked against tested local files. No gate changed. Larger-model quality and runtime are not claimed until actual results are retained and reviewed.
