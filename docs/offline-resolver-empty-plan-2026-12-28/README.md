# Offline dependency admission and actual empty resolution plan — 2026-12-28

Parent: c4530d307c64b57e08be3308d29957064119cc92; draft PR #2 feature head: c7d4f84478a0a70a7ed22924048cf0a30544b9f7.

## Actual reproduced defect

The previous preflight inspected unexpanded requirements and allowed bare archive filenames. pip 25.1.1 actually expands environment variables after stripping comments and interprets bare wheel/sdist filenames (including extras and markers) as local file inputs. Two real isolated miniature installations used a valid local wheel outside the verified inventory, once by bare filename and once through an environment-expanded file URI. In both cases the parent printed:

    Processing ./outside_probe-1.0-py3-none-any.whl
    Would install outside-probe-1.0
    No broken requirements found.

The parent returned success even though the required external package had not been installed. No network request was performed; the external fixture was local. A separate parser-only probe demonstrated expansion to an example.invalid URL without making a network request. The regression never attempts such a remote dependency.

## Change

Align comment admission with pip; refuse active environment interpolation, archive filename references (including local-version wheel names and extras/markers), and attached non-comment hash characters in the requirement name/specifier. Ordinary named requirements, version constraints, extras, markers, comments and versioned distribution names ending in archive-like suffixes remain admitted. Existing direct URL, options and wheel dependency restrictions are unchanged.

Independently require pip's actual dry-run JSON report to contain an empty install plan before returning success. Nonempty/missing invalid plans fail and the new environment rolls back; a prior environment remains untouched. The report is removed on success. This uses the same pip generation required by the existing dry-run path and does not change model/provider rules or release acceptance criteria. The real current requirements file uses named packages and does not require the newly rejected forms.

## Executed evidence

Linux Python 3.13.5, real pip 25.1.1 and actual system ffmpeg. The five relevant production functions (target, digest, verify, _local_requirements_only, install) were reconstructed verbatim from the exact current parent module and independently SHA-256 matched against that module. The modified five functions were similarly matched to the published candidate content. Surrounding archive/build code was not executed in this harness.

    python -m pytest -q tests/test_bundle_requirement_preflight.py --tb=short
    Parent: 12 failed, 10 passed (19.88 s).
    Candidate: 22 passed (9.27 s).

The independent post-admission test deliberately bypasses only the lexical check in an isolated test with a local external wheel, and proves that an actual successful pip dry-run with a nonempty install plan is now rejected and rolled back. The normal miniature offline install actually imports the bundled package, resolves its requested extra/marker, ignores an injected index environment setting, and preserves an existing environment on a repeated install.

Exact candidate source blob: 19218dae00210cd9ed5cdc596ed8cbf492573faa.
Exact executed test blob: 49c14ca737cb6ac89d04a23e0b85ffc8c5e67cef.

Source-function SHA-256 (parent/candidate; AST source span, excluding trailing newline):
- target: 9073304e90f1f356a2959ef0c21884d6e2b6a0adb95ce7a5c5c37e3f3129cfc9 (unchanged)
- digest: bfcdf248238c2e621c1d741d2b9447da045ff64de2d193a8d9ba25f586c4233c (unchanged)
- verify: 354695cc6c320d24aa11a02110ed64e083aa90ff43695b72c4e99bce03a71a63 (unchanged)
- _local_requirements_only: 15831406d746362d0ee81bd32efb369e6207bae2249703eb105d35f71494d040 / 75d24a5e0d5821ab2dae22b17ffabf640acf25fe9ab9a0cd7117ffd7a3c35053
- install: fa9532fe3735d055e13f5628e624e8161a0d977a2d2f7f1eb2bcf179ef2a148d / 23716bd58fe35aca8e5464a682ce94f5c47587d6c700ef896981ffe05a847194

## Remaining

Renewed hosted job log 159155279324 returned HTTP404 BlobNotFound at 18:20 UTC; the four exact draft-head push runs still report failures (51499765913, 51499765877, 51499765900, 51499765927). Direct Git DNS unavailable; PyAV, faster-whisper and yt-dlp absent locally. No new hosted job dispatched. This is actual offline installation of small test wheels, not complete dependency-bundle or whole-application resource verification. No fresh native speech, translation/summary, live provider, browser or full-bundle qualification. Keep v0.3.0 and all original release gates open.
