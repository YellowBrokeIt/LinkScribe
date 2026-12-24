# Shared cgroup memory evidence — 11 December 2026

Exact parent `8fa7f8b226c9435005a6f1782bcbde80b0d7ec93`, draft PR #2, version 0.3.0. QA-only checkpoint; no application or acceptance-gate change.

## Actual parent language verification

[Independent QA 48705995892](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48705995892) finished. Fresh Linux installation, Python 3.11 and 3.13 regression jobs, real upload/PyAV/Whisper/SQLite/exports, and translation execution passed; [platform](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48705995867), [browser](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48705995921), and [archive](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48705995945) workflows passed. Combined actual summary coverage failed: English 3/3, Greek 1/3 structural. Both short Greek responses finished but exceeded the existing limit: workshop 808/654 characters at 202.545 seconds, quotation 811/644 at 192.698 seconds. The workshop also changed a conditional postponement to past tense and repeated earlier facts. Neither response was saved as a summary; original transcripts and exports survived. Direct failure remains unresolved.

The long Greek case passed structurally again in 1473.598 seconds (22 inference requests), slower than the previous 700.451 seconds. Its actual saved summary includes the new separately labelled verbatim closing excerpt with authentic 855.5-second timestamp and Speaker 1, all four assigned checks and permission scope, and survives reload/export. The generated prose still omits the volunteer contrast and unpaid quote, has grammatical errors, and includes clipped/malformed chapter titles. No semantic approval or stable latency claim.

Actual short summary artifact 16484715934: ZIP SHA256 e19b94026219ec282db976f69f617cb129f48c6f68a5f737678a71ea2b23600b, evaluation JSON SHA256 50afae3118d385ac5522b1f1a9fb297fb1305d849b87f56dd7bb536ef3ec3e3d. Long artifact 16485596874: ZIP SHA256 3ef61f8a72f55383c9e67464dd9dea1bca81721e60b67036be7745c9a715afed, evaluation SHA256 9b21e861969b1646363c8d364fbab7c8b62e4e3179e1c4d8a50dc4ea801e64f7.

## Resource instrumentation

The existing process-tree RSS/PSS and OS memory samples cannot identify a container's effective memory cap. The shared ProcessMemory sampler used by the full application and long-summary wrappers now additionally checks that sampled PIDs share a cgroup-v2 namespace and membership. It reads the shared leaf's charged bytes and visible ancestor memory.max/current, retains first/last and peak sampled leaf usage, minimum observed visible headroom, and flags incomplete samples, scope/limit changes, missing counters or differing namespaces. This does not add process RSS to cgroup usage, and no budget comparison or acceptance rule is weakened. A null visible limit is not proof of unlimited memory; hidden ancestor constraints, unrelated activity/cache, process migration and short unsampled peaks can affect the measurements. The instrumentation does not approve whole-machine fit. Non-v2/unsupported environments retain explicit unavailable evidence.

## Verified local execution

Direct git clone DNS failed. Exact parent source recovered from archive artifact 16483837177, manifest matching parent and inner ZIP SHA256 37c34d184ea6327126c8c675215b8802709d755f12fec251d7f49878ad68601b. Parent file blob identities 5a165238ce9f515ac49edc46c7a4f13745dc3a1c and 04d472a3783aedeb7edccd656dfaa8accefa4ec9 verified against GitHub.

37 focused tests passed (tests/test_workflow_memory.py, tests/test_summary_memory.py, tests/test_quality_workflow_contract.py) and compileall passed. New controls cover ancestor constraint despite unlimited leaf, deduplicated PIDs, negative headroom, changed cap, mismatched membership, unsafe membership, missing counter and incomplete reporting. Linux-specific mock namespace test is skipped on other platforms. Actual local cgroup read (five samples): OS-reported total 6236819456 bytes, visible memory.max 4294967296 bytes, sampled leaf usage 703496192 bytes, minimum visible headroom 3591471104 bytes. These are idle environment counters, not model or app-workflow measurements. No fresh native workload run; no whole-machine fit approval.

Tested blob identities:
- tests/smoke_full_local_workflow.py 44ed9ced4ce439ac5ccdca817eb71ca09c0a43d4
- tests/test_workflow_memory.py 1ebc29e715f2abfff81cb0cf41c30148133872d6

Stage on a separate review branch to avoid automatically triggering another expensive full native language run solely for a QA sampler change. Integrate with the next feature change after checking the expected head and changed paths. Native workload, language quality, provider, ASR/speaker and full resource gates remain open.
