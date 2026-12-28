# Linux foreground hard-kill recovery — 2026-12-28

Parent 896645f602aa10369300c28820b41708ec9b61bb, draft feature head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Read V1-RELEASE-GATES.md and latest PR continuation 8144255399. Version 0.3.0 remains unchanged.

## Actual defect and correction

A parent-only SIGKILL orphaned both an already-ready Uvicorn server and a child still in ASGI startup. The foreground child now arms Linux PR_SET_PDEATHSIG with SIGTERM before executing the identical Uvicorn command. A parent PID check covers death before arming; an arming failure stops startup. No preexec_fn, non-Linux change, detached-server change, or new dependency. SIGTERM allows normal server shutdown rather than forcing immediate termination. A blocked or uninterruptible server is not guaranteed to terminate within a deadline; this is not whole-process-tree or model-job cleanup qualification.

## Verification

Recovered historical source ZIP artifact 17728649153; inner ZIP SHA256 ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc matches manifest at 4fd493d. Reconstructed exact current desktop_launcher.py blob 0b5cd7ad70f97bc37a320e4927830a0fe51b66d8. Actual Python 3.13.5 / Uvicorn 0.48.0, ephemeral loopback ports, minimal owned ASGI fixture (not the whole LinkScribe app).

- Parent: 1/3 passed, two failures "orphaned foreground server" (21.36s). Both orphaned processes were cleaned up by test.
- Candidate: 4/4 passed (8.74s), including real ready graceful shutdown, pre-readiness interruption, unchanged detached lifetime, and already-missing parent guard.
- Combined with hash-verified current tests/test_launcher_concurrency.py and tests/test_launcher_health_deadline.py: 16/16 passed (12.78s).
- Candidate blob 2aca99250eaccca7675bb0e3cfcf594ab29a39b9; test blob d289fbcd2f45fe176fa8ef5591f65c44f95f0253.
- Direct Git DNS failed; PR run 51499775348 Ubuntu job 159155279324 log request returned HTTP404 BlobNotFound on this run. No redundant hosted execution.

Reproduce: python -m pytest -q tests/test_linux_parent_death.py tests/test_launcher_concurrency.py tests/test_launcher_health_deadline.py

No actual fresh inference, full packaged installation, full current application restart, or gate closure. Preserve detached ownership and all existing release criteria.
