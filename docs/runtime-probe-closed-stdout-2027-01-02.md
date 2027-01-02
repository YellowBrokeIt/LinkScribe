# Runtime probe cleanup after stdout EOF — 2027-01-02

Parent f14ed13d3eb5a0a4e16de5a533634a2366c430fc, verified 234 commits ahead and zero behind draft PR #2 head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Read V1-RELEASE-GATES.md acceptance table and parent runtime-probe-process-cleanup evidence. Preserve the feature branch and stable branch.

## Reproduction and correction

A wrapper can start a sleeping child with stdout redirected to /dev/null and then exit. The previous EOF path reaped the leader before process-group cleanup, so even an invalid/nonzero version response or a successful version probe leaked the child. Four real Linux regressions reproduced live children; test cleanup killed each. Where waitid/WNOWAIT is available, observe the leader exit without reaping and reuse the existing isolated group cleanup before reaping. Preserve the actual exit status, four-second deadline, 64 KiB cap and all version admission/security rules. A wrapper closing stdout before its legitimate exit still gets its original result. Windows and platforms without WNOWAIT retain prior behavior. Descendants leaving the process group remain out of scope.

## Local verification

Parent runtime blob 72659991e67bc6f97a738d8c77326812983e1fe4; parent cleanup tests 1533ad53c894b793c48c9dbeca56eee3462fcc86; unchanged Deno tests 0d689dcf408fb9715c28d203c811a2d74eb6eb7d. All three parent local files matched their Git blob hashes.

New controls on parent: 0/4 passed; all four failed the live-child assertion. Candidate: 31 passed in 25.50 seconds (including all old controls), wall 27.33 seconds, peak RSS 104592 KiB, exit 0.
Command: PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 /usr/bin/time -v python -m pytest -q tests/test_runtime_probe_process_cleanup.py tests/test_deno_version_admission.py
Tested candidate blobs: runtime d84e3ac5192e54b180960cbb79f60dc44d522366, cleanup tests 7a1c440ce5f6357f17acd931431b356e68ccaac1. Real Linux subprocesses and /proc checks, not real provider or model execution. RSS is test process only.

## Limitations

Git ls-remote failed DNS resolution; av, faster_whisper and ctranslate2 absent. Rechecked feature head workflows (four failures); fetching job 159155279324 logs again returned HTTP404 BlobNotFound at 2027-01-02T06:18:11Z. No redundant hosted run requested. Full application, native macOS/Windows, actual source acquisition, speech, semantic quality and resource qualification remain unverified. Separate new review branch retains the cumulative work; no gate or release version changed.
