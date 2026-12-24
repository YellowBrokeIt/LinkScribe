# Final downloaded-media filename admission — 24 December 2026

Parent: ce4c697561533a784449f4c9933335737dc39a9f (latest isolated review/runtime-executable-binding-2026-12-24).
Draft PR #2 head at selection: c7d4f84478a0a70a7ed22924048cf0a30544b9f7.
Read docs/V1-RELEASE-GATES.md and continuation #8024808338 first.

The production downloader requests exactly one output named audio.%(ext)s, but
its post-transfer admission previously accepted any lone file whose name
started with audio. and ended in a supported media extension. A leftover
audio.f140.m4a, audio.part.mp4 or similarly named intermediate could therefore
reach recognition as though it were the final media. This is a reproduced
boundary defect with controlled filenames, not a diagnosis of the historical
provider failures.

Require the case-insensitive exact stem audio after the existing ambiguity
check. Valid extensions, case-insensitive matching, multiple-file rejection,
non-media .part behavior, regular-file, nonempty-file and size checks, metadata
identity, runtime, network access and existing cleanup policy are unchanged.
No provider restrictions are bypassed. Do not silently select a final file
when another supported-suffix candidate exists.

## Local verification

Command: python -m pytest -q tests/test_final_download_name.py

Direct local Git access failed (DNS). Reconstructed the entire exact production
_download_source_audio function in a minimal importable harness with identical
constants and job shape, synthetic downloader and actual temporary files.
The normalized function SHA-1 (trailing newlines excluded) matched the connector
source before and after the single replacement:

- Parent c8ab38882a8e5a1a19647593601aa6333c9c3ddc (6616 characters).
- Candidate c94fb742334795e8053807cfc45dd7d559ad9ac4 (6898 characters).
- New test Git blob 49ab5058b21e9f5243b22c48861de3892cb96569.

Parent: 8 passed, 4 failed (all four unexpected lone filenames were accepted).
Candidate: 12 passed in 0.08 seconds. Tests also verify the original output
template, validated metadata object reuse, exactly one acquisition, existing
case behavior, ambiguity rejection and unchanged payload. The committed tests
import the real application when its dependencies are installed. Local
verification is an isolated source-function/real-filesystem test, not full
application, real yt-dlp, native recognition or real provider execution.
No claim of broader semantic quality or a new release-gate pass.

## Infrastructure and continuation

All four exact draft-head push runs still report completed/failure. The last
targeted Ubuntu retry 159211952554 remained failed. Public GitHub Actions status
reports operational, but repository runner recovery is not established.
Avoid repeated costly dispatches. Keep this on an independent review branch
extending the existing tested isolated lineage; retain all prior changes.
Fresh native model, actual link and full browser/application/installation
verification, broader semantic/speaker accuracy and whole-machine resource
qualification remain open. No version or release criteria changed.
