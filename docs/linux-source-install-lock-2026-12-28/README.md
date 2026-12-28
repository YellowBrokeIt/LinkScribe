# Linux source installation coordination — 2026-12-28

Parent a3ccd22bb8a8c7714c713ee5c8a1940bc949c5bb, active feature and draft PR #2 at c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Read V1-RELEASE-GATES.md and the latest continuation comment 8141835300 and its evidence. Parent source shell, desktop shell, and existing offline-script tests were fetched and matched Git blob IDs before execution.

## Actual failures and correction

The parent source entry point created the venv and ran pip before acquiring the Python launcher startup lock. Two concurrent fresh source invocations both ran actual Python venv creation against the same directory (two venv log entries). Controlled dependency-command tests also reproduced simultaneous pip entry, pip execution while an external process held the desktop launcher's actual kernel flock, and continued launch despite a simulated flock failure.

The source shell now acquires the same persistent .startup.lock inode with util-linux flock, waits at most 120 seconds to acquire it, and performs venv creation and pip under that lock. The subshell exits and closes its descriptor before launching the Python entry. Missing flock or lock failure stops source preparation; pip failures still propagate. Existing offline bundle paths never invoke pip or this new flock command. The source-install dependency and wait behavior are documented in README.md.

## Verification

- Exact parent shell blob 806b980875a8c0119d9bd76cace67ba3fa0d5462: 2 passed / 4 failed in the new six-test suite; 4.38 seconds. The actual fresh-install test recorded two venv creations, whereas both miniature installs happened to complete. This demonstrates a real race, not a claim that the earlier venv was corrupted.
- Candidate: 6/6 new controls plus all 8 existing exact offline-launch controls, 14 passed in 4.42 seconds. Actual local fresh venv creation and pip installed a generated local wheel twice sequentially, with one venv creation, both entry shims importing the installed module and pip check passing. No model or network dependency was installed. Other process tests used actual shell/flock and controlled pip commands; descriptor 9 was checked absent from the entry shim. Bash syntax check passed.
- Tested candidate blobs: start_linux.sh 2d1f886a31e0d3bfee82c13643c0ef9298b7a0d0; tests/test_linux_source_install_lock.py de56c52da69801b90eccef9c34a6ee95d164e6a2. Unchanged exact offline tests 34303c897a626865e4243b5febe207d97d17aec9 and launch.sh cba80fc86482fa9832c19c4d14081711255e1d40.
- Reproduce: python -m pytest -q tests/test_linux_source_install_lock.py tests/test_offline_launch_scripts.py

## Limitations and next work

This serializes preparation with cooperating startup operations, not upgrades while an already-ready server runs; pip still runs on each source invocation as before. The lock wait cap is not a pip execution timeout, and the 120-second full contention interval was not waited out in testing (failure branch tested with shim). Parent-only hard kill of a foreground server, complete current application, native media/model quality, whole-machine resource limits and full dependency-bundle installation remain unqualified. Direct Git DNS failed; renewed hosted job 159211954706 log returned HTTP 404 BlobNotFound. No expensive hosted rerun requested. Version 0.3.0; no acceptance gate changed or closed. Continue full source/runtime integration and real bilingual/provider/packaged qualification.
