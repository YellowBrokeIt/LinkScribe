# Runtime symlink binding — 28 December 2026

Parent: 20c4a98628422874f555272909d82dcf38153cfc. Draft feature: c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Latest continuation: PR #2 comment 8150171143. Read the release gate document and continuation before choosing work.

## Reproduced issue and correction

A supported Deno/Node runtime found through PATH could be checked via a symlink, then that executable or its containing directory alias could be retargeted to a version below the configured floor before the downloader invokes the path. The exact parent uses abspath, which does not resolve symlinks. All four real-process regression cases failed: selected paths returned deno 2.2.9 or v24.22.0 instead of the checked deno 2.3.0 or v24.22.1 fixture. Resolve the real absolute path before probing and return that same path. A subsequent selection refuses the now-unsupported alias. No runtime minimum, downloader access policy, provider route or release requirement changed.

## Verification

Python 3.13.5, pytest 9.0.2, local Linux. Parent runtime_check.py blob 6989942d3bc85c0e48d221aa8fde2233ca0a6cfd and existing tests/test_runtime_executable_binding.py blob 7d8037468754a3147347b3b9547bcc2f62fda242 matched fetched sources byte-for-byte. Parent new regression 0/4; candidate combined 14/14 (0.13 s). Real shell processes and filesystem symlinks used, but the version-reporting binaries are controlled fixtures rather than installed Deno/Node or real yt-dlp dispatch. Candidate production blob 343b038bbfcce1cd5196cf967f83d6af5895af8e; new test blob 030efdeaf661797588340276c714347b47fbf730.

Reproduce: python -m pytest -q tests/test_runtime_executable_binding.py tests/test_runtime_symlink_binding.py

This pins symlink targets, not file contents: an in-place replacement/removal of the resolved target or a wrapper that dispatches another binary can still change runtime behavior. Windows/macOS execution and genuine provider access remain unverified. Direct Git DNS failed; renewed hosted Ubuntu job 159155279324 log request returned HTTP404 BlobNotFound. yt_dlp, faster_whisper, av, ctranslate2 absent locally; no redundant hosted run. Full current app integration and native/bilingual/provider/package qualification remain open. Version 0.3.0; no gate changed or closed.
