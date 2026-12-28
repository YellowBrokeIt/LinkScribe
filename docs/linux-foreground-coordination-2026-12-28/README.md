# Coordinated Linux foreground startup — 2026-12-28

Parent f887171460ee3aa2007063dd3ff77fb584b88d97, active feature and draft PR #2 at c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Reviewed docs/V1-RELEASE-GATES.md and continuation comment 8140737570 before choosing work.

## Reproduced failures and fix

The old start_linux.sh directly executed Uvicorn, bypassing the desktop launcher's startup lock and installation identity check. A second foreground invocation and an occupied foreign port both executed the application's lifespan startup before Uvicorn's failed bind (actual logs: "Application startup complete", then Errno 98 address already in use). Thus duplicate recovery work could run even though the second server never served requests. The parent also did not provide a bounded shutdown during a deliberately stalled lifespan startup; the parent regression attempt timed out and its owned fixture process was cleaned up.

The Linux foreground entry now uses the same identity-checked, lock-serialized startup path as the desktop entry. It preserves console/redirected server logs, no automatic browser, local-only binding, source installation and offline-bundle no-pip behavior. It reports an already-healthy matching installation and exits without stopping it. For an owned foreground child, signal handlers record SIGINT/SIGTERM, check cancellation during lock wait/startup and reap only that child. The foreground child remains in the caller's process group. Desktop and default Windows entry behavior remain unchanged. The README documents the reuse behavior.

## Verification

Recovered Actions artifact 17728649153 from 4fd493d84dce8eeb241f908f851e5e0c1633604e. Verified inner source ZIP SHA-256 ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc. Reconstructed exact current desktop_launcher.py (parent blob 40092fac3ab9a6427590966f09e2d6c00abc8d88) and runtime_check.py (6989942d3bc85c0e48d221aa8fde2233ca0a6cfd) using source deltas and Git blob checks. The unchanged script, README and existing offline-script test parent identities also match. Other app/backend/frontend modules are historical; this is not complete exact-current source.

- Two direct parent regressions reproduced duplicate lifespan startup before the failed bind; existing direct-Uvicorn termination did shut down a ready server (exit -15 versus wrapper 143, not a separate parent defect). Parent stalled startup run timed out. No numerical full parent suite pass rate claimed.
- Six new actual Linux shell/Uvicorn process controls passed (26.85 seconds): foreground reuse, desktop browser command shim, occupied foreign port without app startup, ready-child termination, startup cancellation, cancelled lock wait, two simultaneous foreground shells. Fixed a fixture interpreter symlink that selected the base Python without Uvicorn and synchronized lock cancellation with the actual open lock FD instead of a fixed delay. Test-only bundle marker and existing interpreter wrapper do not certify a fresh dependency installation.
- Forty-six existing launcher, shell, Windows-entry behavior, startup-lock and health-deadline tests passed (12.47 seconds). Windows behavior controls ran locally on Linux; not native Windows.
- Real historical LinkScribe FastAPI/Uvicorn app with a seeded Greek SQLite record, candidate launcher/scripts and exact current runtime_check.py: two fresh foreground processes, actual loopback /health, homepage, Greek search, saved record, TXT export, backup ZIP, second foreground reuse and clean parent-only SIGTERM; record JSON and TXT bytes identical across restart. Two startup times: 3.188 and 2.881 seconds; sampled combined RSS 234139648 and 219381760 bytes (two processes). This is an idle/API snapshot, not peak memory or model resource qualification.

Reproduce focused tests from the checkout with:

    python -m pytest -q tests/test_linux_foreground_coordination.py
    python -m pytest -q tests/test_offline_launch_scripts.py tests/test_desktop_launcher.py tests/test_launcher_concurrency.py tests/test_launcher_health_deadline.py tests/test_windows_launcher_entry.py

Tested blobs: desktop_launcher.py 0b5cd7ad70f97bc37a320e4927830a0fe51b66d8; start_linux.sh 806b980875a8c0119d9bd76cace67ba3fa0d5462; tests/test_offline_launch_scripts.py 34303c897a626865e4243b5febe207d97d17aec9; tests/test_linux_foreground_coordination.py 92d9884f80013dd6b2bd62e50728b1d31d728d15; README.md 11fbe83824ee26999d48eb7c4bcff59bcb4fa067.

## Remaining qualification

A foreground launcher killed with SIGKILL alone cannot run its cleanup handler; the caller's process group contains the owned server, but parent-only hard-kill behavior is not qualified. Source checkout pip installation still precedes the shared startup lock; this change does not serialize pip or alter its existing behavior. No actual current complete source, real dependency bundle, native ASR, provider acquisition, semantic inference, full browser or whole-workload resource pass is claimed. Native faster-whisper, PyAV and yt-dlp are unavailable locally; provider-runtime test collection exposed the missing yt_dlp module. Direct Git DNS failed; renewed hosted job 159211954706 log retrieval returned HTTP 404 BlobNotFound on this run. No redundant expensive hosted rerun. Version 0.3.0; no acceptance gate changed or closed. Continue full cumulative source/runtime recovery, native/provider/bilingual/packaged qualification, and review hard-kill foreground ownership before promoting.
