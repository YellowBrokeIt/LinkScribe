# Marian model setup filesystem errors — 2026-11-29

Parent: c4113128d732798c5b0cb3e625b16e4fd1d9902a, draft PR #2. Read V1-RELEASE-GATES.md and marian-http-transport-2026-11-29/README.md. The preceding hosted PR test run 46294894642 completed with success.

The cache root may be an existing file, or the disk-space probe may fail during repair. Both OSError paths previously escaped the controlled TranslationError handler before any download. Move directory creation and disk-space probing inside the existing preparation error boundary. Preserve the specific low-space error, original underlying cause, cache verification and existing 2.2 GB threshold. No model or release criteria changed.

Local Python 3.13.5 isolated production prepare_model function, real pathlib operations, simulated disk probe error and low-space result, dependency imports stubbed solely to reach pre-download setup. Before: 2 failed, 2 passed (0.09 s). After: 4 passed (0.03 s). Existing file bytes and both direction cache sentinel files remain intact; no downloads or temporary preparation directories. Existing cache verification was observed through a stub, not actual model validation. No native conversion/inference, full application, or hosted verification of this new checkpoint yet.

Original function Git blob: db169132015ae24ac605edf703a15a8171549f5b. Corrected function Git blob: dc87ad2cf84dfd480ac68ad7a8fb93ae6aebce15. Test Git blob: 906f2409d62c3999d43d428513848c1c8fda938b. Both function blobs matched the locally executed source exactly. No version or gate changes; semantic quality, live providers, and whole-machine limits remain open.
