# Launcher child readiness race — 2027-01-01

Parent ffae40168bd12f789b07bc69f84b370443b99bab (review/asr-short-pause-coverage-2027-01-01), feature/draft PR #2 c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Compared: 208 ahead, zero behind. Read release gates and preceding evidence. Recovered parent desktop_launcher.py from retained runtime overlay and verified exact Git blob 9fa2a3c26a7db9fde8e1321d9cbc37576aa121d8.

## Reproduction and fix

After launching a child, the readiness loop checked child status before probing HTTP health, but not after the probe. An exited child (status 23) could be returned as ready if a competing service answered with a valid installation health response. Reproduced with real subprocesses and a real loopback HTTP server; its health response is sent only after the child exits. New check polls the owned child again before accepting positive health and reports the exit status. It never stops the competing service. Initial reuse behavior, time limits, supported platform rules and ownership/cleanup policies remain unchanged. No guarantee that the server will not exit immediately after the final check, and no new PID-authentication claim.

## Verification

Same five focused tests on exact parent: 2 passed, 3 failed (DID NOT RAISE LauncherError; real HTTP 200). Candidate: 5 passed in 4.73 seconds (exit 0), wall 8.23 seconds including startup, peak RSS 130344 KiB. Actual subprocesses, loopback HTTP, lock and ownership checks. Two tests simulate the health result; the loopback test simulates only initial connection refusal for platform independence, uses actual health probe afterwards and confirms the other service still responds. Tested on Linux, not native Windows/macOS. Production blob 8ce755d9fe60b2e551e1af65417711556cba0b8a, test blob 7f61806eaba6a6645934fb4fa133c5a9687103bd. Reproduce: python -m pytest -q tests/test_launcher_child_ready_race.py --tb=short.

## Open work

Direct Git checkout again failed DNS resolution. Local pip download of faster-whisper returned no matching distribution (no available versions); public package exists, but this runtime lacks a usable package route. Prior source archive search yielded no matching file; retained overlay is partial. Fresh request for exact feature job 159155250522 returned HTTP 404 BlobNotFound at 07:23 UTC; no diagnosis of unavailable hosted logs, no redundant hosted run. This isolated cumulative review checkpoint is not a PR integration, full installation, full application/real model test, or semantic approval. No acceptance gate weakened or closed; version unchanged (0.3.0).
