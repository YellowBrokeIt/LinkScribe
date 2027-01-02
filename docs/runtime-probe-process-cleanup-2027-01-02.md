# Runtime probe process cleanup — 2027-01-02

Parent `fa41b58e76e930e608d1e594d07091b016749d70`; draft PR #2 head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Parent is 233 commits ahead, 0 behind the PR head. Read release-gate record and latest library-generated-write-integrity evidence before work. No reset, release, model, provider or version change.

## Defect and correction

A POSIX runtime version probe could time out or exceed its stdout limit and leave a live subprocess of the runtime wrapper. Three actual Linux process tests reproduced this, including when the wrapper itself exited before the timeout. Each failing probe could leave a 60-second sleeper; the original tests explicitly cleaned up their children. This could accumulate resources across diagnostics/link attempts.

Use an isolated POSIX session for version probes; on unsuccessful capture before reaping the leader, kill that probe's process group and reap the leader. Retain the four-second capture deadline, 64 KiB limit, exit-status and version validation. Successful capture and the Windows implementation are unchanged. Children deliberately leaving the session are not covered. No provider access change.

An exact existing Deno admission suite also failed one test because its previously accepted Node 24.22.1 fixture predates the existing production minimum 24.24.0. Correct the fixture to accept the current minimum and reject 24.23.9 and both original older versions. Do not change the production version table.

## Verification

Local source reproduced byte-for-byte from GitHub:
- runtime_check.py parent 575c75a6c7124fe450438e8a6ba14f12cd846f2f; candidate 72659991e67bc6f97a738d8c77326812983e1fe4.
- tests/test_deno_version_admission.py parent 80d9f526d24026187cc2c45bf1fa285e85b054c4; candidate 0d689dcf408fb9715c28d203c811a2d74eb6eb7d.
- tests/test_runtime_probe_process_cleanup.py 1533ad53c894b793c48c9dbeca56eee3462fcc86.

New controls parent 5 passed / 3 failed with live child process assertions; candidate 8 passed. Old Deno suite unmodified 16 passed / 1 failed. Final:
```sh
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 /usr/bin/time -v python -m pytest -q tests/test_runtime_probe_process_cleanup.py tests/test_deno_version_admission.py
```
27 passed in 17.44s; wall 18.96s, max RSS 104072 KiB, exit 0. Real child processes, actual pipes, exit statuses and Linux /proc state; controlled version executables rather than live provider or actual native model. RSS is test process only.

## Remaining limitations

Git clone DNS resolution failed. Local av, faster_whisper and ctranslate2 absent. Rechecked exact PR head push workflows, four failures, and fetched Ubuntu job 159155279324 logs; HTTP 404 BlobNotFound at 2027-01-02T05:16:45Z. No redundant hosted run requested. Full checkout, macOS/Windows process behavior, real provider acquisition, browser, native speech and bilingual semantic gates remain unverified. Separate new review branch preserves cumulative history without moving the draft PR or another branch. No gate weakened or closed.
