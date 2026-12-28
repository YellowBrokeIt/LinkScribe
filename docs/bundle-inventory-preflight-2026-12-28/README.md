# Offline bundle inventory admission — 2026-12-28

Parent: e707ecfe913ac4320da4dbd3bd22bb5417341923; draft feature/PR #2 head at start: c7d4f84478a0a70a7ed22924048cf0a30544b9f7.

## Reproduction and change

The builder could produce a 2,049-member archive which the extractor's existing 2,048-member limit would reject. The extractor also constructed ZipFile and its whole central-directory allocation before applying that limit, including when a forged trailer underreported the real count. Standalone verification parsed an unbounded manifest file despite the extractor's existing 1 MiB manifest cap.

Share the existing member and manifest caps between build, verification and extraction. Check the directory trailer and scan actual fixed-size central headers before constructing ZipFile, with bounded count and a new 16 MiB ceiling for central-directory metadata (not wheel payloads). The latter intentionally rejects unusually metadata-heavy repacks; generated bundles use short filenames and no large central comments. Ordinary STORED, DEFLATE, BZIP2, LZMA and ZIP64 remain supported. No provider, model or release acceptance criterion changed.

## Executed verification

Recovered nested candidate source archive from GitHub Actions artifact 17728649153, commit 4fd493d84dce8eeb241f908f851e5e0c1633604e; archive SHA-256 ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc matched the manifest. Reconstructed the exact current parent distribution/linux_bundle.py (Git blob 8147836f87161481dffce532330cd3d4a091fe01).

On Linux Python 3.13, exact parent against the original nine new tests: 4 passed, 5 failed (the five admission defects). Candidate against those nine: 9 passed. Final new tests including the exact 2,048-member limit and actual ZIP64 trailer: 11 passed. Candidate source blob 52095fc80943a53ba6aa3b587833326d84dc272e; final test blob 43d315046002bd3899ec2a045e35cdc7121dc0bf.

Combined historical bundle tests and new tests:
    python -m pytest -q tests/test_linux_bundle.py tests/test_bundle_inventory_preflight.py -k 'not install and not extras and not incomplete_dependencies' --tb=short
23 passed, 9 deselected. A separate actual tiny-wheel offline installation test passed in 5.91s, including import from the new venv and refusal to overwrite an existing environment. An attempted unfiltered combined run timed out after 16 progress dots; it is not counted as a complete pass. Historical tests/test_linux_bundle.py blob 2db6a261170f278bd21d204090ceeff63b7beaed was used, not claimed to be the newest file.

A separate one-run-per-version measurement used the same 16,869,025-byte ZIP with 257 entries and maximum-length comments; both versions rejected it, parent after ZipFile allocation and candidate before allocation. Parent max process RSS 129,304 KiB (1.28 s), candidate 95,756 KiB (0.99 s), from /usr/bin/time. This is a local metadata rejection measurement, not full application resource qualification.

## Remaining

Renewed hosted job log 159155279324 returned HTTP404 BlobNotFound. All four exact draft-head push workflows report failures and expose no artifacts; causes remain unverified. Direct Git DNS unavailable; local PyAV, faster-whisper and yt-dlp are absent. No fresh native speech, provider, browser or full dependency-bundle installation evidence. No new hosted job dispatched. Keep v0.3.0 and all v1.0 release gates open. Continue full-current integration and real supported workflow qualification.
